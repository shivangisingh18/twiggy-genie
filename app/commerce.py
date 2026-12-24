"""One implementation of policy for REST, shared carts and every MCP client."""

import math
import os
import secrets
import time
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select

from .db import ALLERGENS, CENTRES, Diet, Order, dishes, normalize, require, restaurants

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
STEP = max(1, int(os.getenv("STAGE_SECONDS", "20")))
TTL = max(1, int(os.getenv("PREVIEW_SECONDS", "300")))


class Filters(BaseModel):
    query: str = ""
    cuisine: str = ""
    veg: bool | None = None
    max_price: int | None = Field(None, ge=0)
    min_rating: float = Field(0, ge=0, le=5)
    max_eta: int | None = Field(None, ge=0)
    min_spice: int = Field(1, ge=1, le=5)
    max_spice: int = Field(5, ge=1, le=5)
    diet: Diet | None = None
    exclude: list[str] = Field(default_factory=list)
    restaurant_id: str = ""
    avoid: str = ""
    limit: int = Field(20, ge=1, le=100)


class Item(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=0, le=99)
    mode: Literal["add", "set", "swap"] = "add"
    replace_id: str | None = None


def diet_ok(d, diet):
    if diet == "jain":
        return d["veg_type"] == "veg" and d["jain_friendly"]
    if diet == "veg":
        return d["veg_type"] == "veg"
    if diet == "eggetarian":
        return d["veg_type"] in ("veg", "egg")
    return diet == "nonveg"


def allowed(user, d):
    p = user.profile
    prefs = user.preferences
    return (
        diet_ok(d, p["diet"])
        and diet_ok(d, prefs.get("diet") or "nonveg")
        and not set(d["allergens"]).intersection(
            p["allergens"] + prefs.get("exclude", [])
        )
    )


def travel_minutes(p, r):
    """Great-circle km, 24 km/h simulated travel speed."""
    lat, lng = CENTRES[p["city"]] if p["lat"] is None else (p["lat"], p["lng"])
    a, b, c, e = map(math.radians, (lat, lng, r["lat"], r["lng"]))
    h = (
        math.sin((a - c) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((b - e) / 2) ** 2
    )
    km = 12742 * math.asin(min(1, math.sqrt(h)))
    return math.ceil(km * 60 / 24)


def details(user, d):
    r = restaurants[d["restaurant_id"]]
    return {
        **d,
        "restaurant": r["name"],
        "cuisine": r["cuisine"],
        "eta": d["prep_minutes"] + travel_minutes(user.profile, r),
    }


def menu(user, rid):
    require(rid in restaurants, "Unknown restaurant", 404)
    r = restaurants[rid]
    return {
        "restaurant": r,
        "dishes": [
            {
                **details(user, d),
                "eligible": allowed(user, d)
                and r["is_open"]
                and r["city"] == user.profile["city"],
            }
            for d in dishes.values()
            if d["restaurant_id"] == rid
        ],
    }


def search(user, f):
    excluded = set(normalize(f.exclude))
    require(excluded <= ALLERGENS, "Unknown allergen")
    found = []
    for d in dishes.values():
        r = restaurants[d["restaurant_id"]]
        if r["city"] != user.profile["city"] or not r["is_open"]:
            continue
        if f.restaurant_id and f.restaurant_id != r["id"]:
            continue
        if (
            f.cuisine.lower().strip() not in r["cuisine"].lower()
            or r["rating"] < f.min_rating
        ):
            continue
        if f.veg is not None and (d["veg_type"] == "veg") != f.veg:
            continue
        if (
            not allowed(user, d)
            or not diet_ok(d, f.diet or "nonveg")
            or excluded.intersection(d["allergens"])
        ):
            continue
        if f.max_price is not None and d["price"] > f.max_price:
            continue
        if not f.min_spice <= d["spice_level"] <= f.max_spice:
            continue
        # A chicken roll at "Biryani Express" is not chicken biryani.
        fields = [d["name"], r["name"], r["cuisine"], r["id"], d["id"]]
        words = f.query.lower().split()
        if not any(all(word in field.lower() for word in words) for field in fields):
            continue
        if f.avoid and f.avoid.lower() in d["name"].lower():
            continue
        row = details(user, d)
        if f.max_eta is not None and row["eta"] > f.max_eta:
            continue
        found.append(row)
    found.sort(
        key=lambda d: (
            d["price"] > user.profile["budget"],
            -d["rating"],
            d["eta"],
            d["price"],
            d["id"],
        )
    )
    ids = list(dict.fromkeys(d["restaurant_id"] for d in found))
    return {
        "restaurants": [restaurants[i] for i in ids[: f.limit]],
        "matches": found[: f.limit],
        "total_matches": len(found),
    }


def invalidate(user):
    user.preview = {}
    user.pending = None


def cart(user):
    lines = []
    for did, qty in user.cart.items():
        d = dishes[did]
        r = restaurants[d["restaurant_id"]]
        require(r["is_open"], "Restaurant is closed")
        require(r["city"] == user.profile["city"], "Outside delivery city")
        require(allowed(user, d), "Dish conflicts with diet or allergen restrictions")
        lines.append(
            {**details(user, d), "quantity": qty, "subtotal": qty * d["price"]}
        )
    total = sum(x["subtotal"] for x in lines)
    return {
        "items": lines,
        "total": total,
        "eta": max((x["eta"] for x in lines), default=0),
        "over_budget": total > user.profile["budget"],
        "requires_extra_confirmation": total > 2000,
    }


def change(user, item):
    values = user.cart.copy()
    did = item.dish_id
    require(did in dishes, "Unknown dish", 404)
    if item.mode == "swap":
        require(item.replace_id in values, "Choose an item in your cart")
        del values[item.replace_id]
    if item.mode != "set":
        require(item.quantity > 0, "Use set with zero to remove")
    count = item.quantity + (0 if item.mode == "set" else values.get(did, 0))
    require(count <= 99, "Maximum 99 per dish")
    if count:
        values[did] = count
    else:
        values.pop(did, None)
    require(
        len({dishes[key]["restaurant_id"] for key in values}) <= 1,
        "Choose one restaurant per cart",
    )
    user.cart = values
    invalidate(user)
    result = cart(user)
    cap = user.preferences.get("max_total")
    require(
        not cap or result["total"] <= cap,
        "Above your meal limit. Update the budget in chat or clear the cart.",
    )
    if not values:
        user.preferences = {}
    return result


def preview(user, second=False):
    current = cart(user)
    require(current["items"], "Your cart is empty")
    user.pending = None
    user.preview = {
        "confirmation_id": secrets.token_urlsafe(24),
        "expires_at": time.time() + TTL,
        "second": second,
        "cart": user.cart,
        "total": current["total"],
    }
    return {
        **current,
        "address": user.profile["address"],
        "city": user.profile["city"],
        "confirmation_id": user.preview["confirmation_id"],
        "expires_at": user.preview["expires_at"],
        "second": second,
    }


def status(order):
    stage = min(4, max(0, int((time.time() - order.created) // STEP)))
    return {
        "order_id": order.id,
        "status": "CANCELLED" if order.cancelled else STAGES[stage],
        "created": order.created,
        **order.snapshot,
    }


def place(db, user, cid):
    ticket = user.preview
    require(
        ticket
        and ticket["confirmation_id"] == cid
        and time.time() < ticket["expires_at"],
        "Invalid or expired confirmation. Preview the cart again.",
        409,
    )
    current = cart(user)
    require(
        ticket["cart"] == user.cart and ticket["total"] == current["total"],
        "Cart changed",
        409,
    )
    if current["total"] > 2000 and not ticket["second"]:
        return {"status": "CONFIRM_AGAIN", **preview(user, True)}
    order = Order(
        owner=user.id,
        snapshot={
            **current,
            "address": user.profile["address"],
            "city": user.profile["city"],
        },
    )
    db.add(order)
    db.flush()
    user.cart = {}
    user.preferences = {}
    invalidate(user)
    user.invite = None
    return status(order)


def orders(db, user):
    rows = db.scalars(
        select(Order)
        .where(Order.owner == user.id)
        .order_by(Order.created.desc())
        .limit(20)
    )
    return [status(o) for o in rows]


def track(db, user, oid, cancel=False):
    order = db.scalar(select(Order).where(Order.id == oid, Order.owner == user.id))
    require(order, "Order not found", 404)
    if cancel:
        require(
            status(order)["status"] in STAGES[:2], "Cancellation window closed", 409
        )
        order.cancelled = True
    return status(order)
