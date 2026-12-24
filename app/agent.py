"""A small LangGraph. All ordering actions use a real, per-request MCP session."""

import asyncio
import json
import logging
import os
import re
import time
from collections.abc import Callable
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import ValidationError

from . import commerce as c
from .db import ALLERGENS, account
from .planner import Plan, action_for, interpret


class Turn(TypedDict, total=False):
    uid: str
    text: str
    call: Callable
    action: str
    plan: Plan
    usage: dict
    reply: dict
    previous: list
    pending: str | None
    city: str


def say(kind, message, **payload):
    return {"reply": {"kind": kind, "text": message, **payload}}


async def plan(state):
    t = state["text"]
    action = action_for(t)
    with account(state["uid"]) as (db, user):
        history = c.orders(db, user)
        pending = user.pending
        # An unrelated reply withdraws the chat authorization opportunity.
        user.pending = None
        if action == "no":
            c.invalidate(user)
        city = user.profile["city"]
    p, usage = (
        await interpret(t, action)
        if action in ("pick", "suggest", "quantity", "swap")
        else (Plan(), {"mode": "local", "usd": 0})
    )
    return {
        "action": action,
        "plan": p,
        "usage": usage,
        "previous": history,
        "pending": pending,
        "city": city,
    }


def route(state):
    return (
        "select"
        if state["action"] in ("pick", "suggest", "swap", "quantity", "usual")
        else "manage"
    )


def preview_reply(state, data):
    with account(state["uid"]) as (_, user):
        if user.preview.get("confirmation_id") != data["confirmation_id"]:
            return say("clarify", "Your cart changed. Can you review it again?")
        user.pending = data["confirmation_id"]
    lines = ", ".join(f"{x['quantity']} × {x['name']}" for x in data["items"])
    message = f"{lines} from {data['items'][0]['restaurant']} · ₹{data['total']} · about {data['eta']} min. Delivery to {data['address']}, {data['city']}."
    if data["over_budget"]:
        message += " This exceeds your default budget."
    if data["second"]:
        message += " Above ₹2,000. Please say yes a second time to place this order."
    else:
        if data["requires_extra_confirmation"]:
            message += " Above ₹2,000, so I’ll ask twice."
        message += " Place this order? Reply yes or no."
    clean = {k: v for k, v in data.items() if k != "confirmation_id"}
    return say("preview", message, preview=clean)


async def manage(state):
    action, call = state["action"], state["call"]
    if action == "yes":
        if not state["pending"]:
            return say(
                "clarify",
                "There’s no current preview. Would you like to review your cart?",
            )
        data = await call("place_order", confirmation_id=state["pending"])
        if data["status"] == "CONFIRM_AGAIN":
            return preview_reply(state, data)
        return say(
            "placed",
            f"Order placed for ₹{data['total']}. I’ll show live updates here.",
            order=data,
        )
    if action == "no":
        return say("declined", "I haven’t placed an order. Your cart is still here.")
    if action in ("track", "cancel"):
        if not state["previous"]:
            return say(
                "clarify", "You have no recent orders. What would you like to try?"
            )
        data = await call(action + "_order", order_id=state["previous"][0]["order_id"])
        return say(
            "status",
            "Your latest order is " + data["status"].lower().replace("_", " ") + ".",
            order=data,
        )
    data = await call("view_cart")
    if action == "clear":
        for line in data["items"]:
            await call("add_to_cart", dish_id=line["id"], quantity=0, mode="set")
        with account(state["uid"]) as (_, user):
            user.preferences = {}
            c.invalidate(user)
        return say(
            "cleared",
            "Cart and meal-specific filters cleared. Your profile still applies.",
        )
    if not data["items"]:
        return say("clarify", "Your cart is empty. What are you craving?")
    if action == "view":
        return say(
            "cart",
            ", ".join(f"{x['quantity']} × {x['name']}" for x in data["items"])
            + f" · ₹{data['total']}",
        )
    return preview_reply(state, await call("preview_order"))


async def select_meal(state):
    call, action, p = state["call"], state["action"], state["plan"]
    items = (await call("view_cart"))["items"]
    if action == "quantity":
        if len(items) != 1:
            return say("clarify", "Which dish should I change the quantity for?")
        with account(state["uid"]) as (_, user):
            cap = user.preferences.get("max_total")
        if cap and p.quantity * items[0]["price"] > cap:
            return say(
                "clarify",
                f"That would exceed ₹{cap}. What new budget should I use? Say ‘budget 600’ or keep your current cart.",
            )
        await call(
            "add_to_cart", dish_id=items[0]["id"], quantity=p.quantity, mode="set"
        )
        return preview_reply(state, await call("preview_order"))
    if action == "usual":
        old = next((o for o in state["previous"] if o["status"] != "CANCELLED"), None)
        if not old or items:
            return say(
                "clarify",
                "I need a past order and an empty cart. What would you like instead?",
            )
        menu = await call("get_menu", restaurant_id=old["items"][0]["restaurant_id"])
        valid = {d["id"] for d in menu["dishes"] if d["eligible"]}
        if any(x["id"] not in valid for x in old["items"]):
            return say("refusal", "That meal is no longer available for this profile.")
        for line in old["items"]:
            await call("add_to_cart", dish_id=line["id"], quantity=line["quantity"])
        return preview_reply(state, await call("preview_order"))
    if action == "swap" and not items and p.meaningful:
        action = "pick"
    if not p.meaningful and action != "swap":
        return say("clarify", "What dish, cuisine or budget did you have in mind?")
    if set(p.exclude) - ALLERGENS or (
        re.search(r"allerg|intoleran", state["text"]) and not p.exclude
    ):
        return say(
            "refusal",
            "I can’t verify that allergy from the menu. I haven’t added anything.",
        )
    # Keep additional restrictions until the meal is cleared or checked out.
    with account(state["uid"]) as (_, user):
        before = user.preferences
        p.max_total = p.max_total or before.get("max_total")
        updated = {
            "max_total": p.max_total,
            "exclude": sorted(set(before.get("exclude", []) + p.exclude)),
            "diet": min(
                [before.get("diet") or "nonveg", p.diet or "nonveg"],
                key=["jain", "veg", "eggetarian", "nonveg"].index,
            ),
        }
        user.preferences = updated
        if any(not c.allowed(user, x) for x in items):
            user.preferences = before
            c.invalidate(user)
            return say(
                "refusal",
                "An existing item conflicts with this restriction. Clear your cart first, then ask again.",
            )
        if (
            p.max_total
            and p.max_total < sum(x["subtotal"] for x in items)
            and action != "swap"
        ):
            user.preferences = before
            c.invalidate(user)
            return say(
                "clarify",
                "Your cart already exceeds that budget. Which item should I replace?",
            )
        if updated != before:
            c.invalidate(user)
    if items and re.fullmatch(r"budget (?:of )?₹?\d+", state["text"]):
        return say(
            "budget", f"Meal budget set to ₹{p.max_total}. Tell me the quantity again."
        )
    replacing = None
    if action == "swap":
        choices = [d for d in items if not p.query or p.query in d["name"].lower()]
        if len(choices) != 1 and len(items) == 1:
            choices = items
        if len(choices) != 1:
            return say("clarify", "Which dish in your cart should I swap?")
        replacing = choices[0]
        if p.query in replacing["name"].lower():
            p.query = ""
        if "less spicy" in state["text"] or "kam teekha" in state["text"]:
            if replacing["spice_level"] == 1:
                return say("refusal", "That dish is already at spice level 1.")
            p.max_spice = replacing["spice_level"] - 1
        p.quantity = replacing["quantity"]
    spent = sum(x["subtotal"] for x in items if x != replacing)
    args = {
        "query": p.query,
        "cuisine": p.cuisine,
        "diet": p.diet,
        "exclude": p.exclude,
        "min_spice": p.min_spice,
        "max_spice": p.max_spice,
        "max_eta": p.max_eta,
        "min_rating": p.min_rating,
        "limit": 25,
    }
    if p.max_total:
        args["max_price"] = max(0, (p.max_total - spent) // p.quantity)
    if items and (not replacing or len(items) > 1):
        args["restaurant_id"] = items[0]["restaurant_id"]
    if (
        replacing
        and "paneer" in state["text"]
        and "paneer" in replacing["name"].lower()
    ):
        args["avoid"] = "paneer"
    matches = (await call("search_restaurants", **args))["matches"]
    if replacing:
        matches = [x for x in matches if x["id"] != replacing["id"]]
    if p.light:
        matches.sort(
            key=lambda x: not re.search("Salad|Sprouts|Idli|Upma|Khichdi", x["name"])
        )
    if not matches:
        subject = p.query or p.cuisine or "meal"
        return say(
            "refusal",
            f"No eligible {subject} match in {state['city']} with these filters. Would you like to try a different dish?",
        )
    if action == "suggest":
        return say(
            "suggestions",
            "Here are a few matches. Tap + to add one.",
            choices=matches[:3],
        )
    best = matches[0]
    await call(
        "add_to_cart",
        dish_id=best["id"],
        quantity=p.quantity,
        mode="swap" if replacing else "add",
        replace_id=replacing and replacing["id"],
    )
    return preview_reply(state, await call("preview_order"))


graph = StateGraph(Turn)
graph.add_node("plan", plan)
graph.add_node("select", select_meal)
graph.add_node("manage", manage)
graph.add_edge(START, "plan")
graph.add_conditional_edges("plan", route, ["select", "manage"])
graph.add_edge("select", END)
graph.add_edge("manage", END)
agent = graph.compile()


class ToolFailure(Exception):
    pass


async def run(uid, header, text, queue):
    endpoint = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    async with (
        httpx.AsyncClient(
            headers={"Authorization": header}, timeout=20, trust_env=False
        ) as client,
        streamable_http_client(endpoint, http_client=client) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()

        async def call(name, **args):
            start = time.monotonic()
            result = await session.call_tool(name, args)
            body = result.structuredContent or {}
            await queue.put(
                {
                    "event": "tool",
                    "name": name,
                    "ok": not result.isError,
                    "ms": round((time.monotonic() - start) * 1000),
                    "matches": body.get("total_matches"),
                }
            )
            if result.isError:
                raise ToolFailure(name)
            return body

        try:
            state = await agent.ainvoke(
                {
                    "uid": uid,
                    "text": text.lower().strip().rstrip(".!?"),
                    "call": call,
                }
            )
            reply = {**state["reply"], "usage": state["usage"]}
        except ToolFailure as err:
            reply = {
                "kind": "error",
                "text": "Please preview again. The cart or confirmation may have changed."
                if str(err) == "place_order"
                else "That action is unavailable. Check your cart, restrictions or cancellation window.",
            }
        except ValidationError:
            reply = {
                "kind": "clarify",
                "text": "Can you specify a quantity from 1 to 99 and a valid budget?",
            }
    return reply


async def stream(uid, header, text):
    queue = asyncio.Queue()

    async def worker():
        try:
            result = await run(uid, header, text, queue)
        except Exception:
            logging.getLogger(__name__).exception("Agent failed")
            result = {
                "kind": "error",
                "text": "Couldn’t reach the ordering tools. Check your cart before retrying.",
            }
        await queue.put({"event": "done", **result})

    task = asyncio.create_task(worker())
    try:
        while True:
            event = await queue.get()
            if event["event"] == "done":
                for chunk in re.findall(r"\S+\s*", event["text"]):
                    yield json.dumps({"event": "delta", "text": chunk}) + "\n"
                    await asyncio.sleep(0.008)
            yield json.dumps(event) + "\n"
            if event["event"] == "done":
                break
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
