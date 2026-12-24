"""Extract search constraints. Only literal user replies can authorize checkout."""

import json
import os
import re

import httpx
from pydantic import BaseModel, Field

from .db import ALLERGENS, Diet, dishes, restaurants


class Plan(BaseModel):
    query: str = Field("", max_length=80)
    cuisine: str = Field("", max_length=40)
    quantity: int = Field(1, ge=1, le=99)
    max_total: int | None = Field(None, ge=1)
    max_eta: int | None = Field(None, ge=1)
    diet: Diet | None = None
    exclude: list[str] = Field(default_factory=list)
    min_spice: int = Field(1, ge=1, le=5)
    max_spice: int = Field(5, ge=1, le=5)
    min_rating: float = Field(0, ge=0, le=5)
    light: bool = False
    meaningful: bool = False


def action_for(t):
    if t in ("yes", "haan", "han", "ha", "हाँ", "yes please", "yes confirm"):
        return "yes"
    if t in ("no", "nahi", "nahin", "no thanks", "stop"):
        return "no"
    if t in ("preview", "checkout", "preview order", "review cart"):
        return "preview"
    if t in ("view cart", "cart", "show cart", "my cart"):
        return "view"
    if t in ("clear", "clear cart", "empty cart", "start over"):
        return "clear"
    if t in (
        "track",
        "track order",
        "track my order",
        "where is my order",
        "order status",
    ):
        return "track"
    if t in ("cancel order", "cancel my order"):
        return "cancel"
    if t in ("my usual", "order again", "repeat my last order", "same as last time"):
        return "usual"
    if re.search(r"\b(swap|replace|less spicy|kam teekha)\b", t):
        return "swap"
    if re.fullmatch(
        r"(?:make it|change (?:it )?to|quantity|isko) (two|three|one|four|do|teen|ek|\d+)(?: kar do| please)?",
        t,
    ):
        return "quantity"
    if (
        re.search(r"\b(show|suggest|list|find|recommend|options|dikhao)\b", t)
        and "order" not in t
    ):
        return "suggest"
    return "pick"


def number(t, pattern):
    m = re.search(pattern, t)
    return int(m[1]) if m else None


ALIASES = {
    "peanut": r"peanuts?|groundnuts?|moongfali",
    "dairy": "milk|dairy|lactose|doodh",
    "tree_nut": r"tree[ _-]?nuts?|nuts?|cashew|almonds?",
    "soy": "soy|soya",
    "gluten": "gluten",
    "egg": "eggs?",
    "shellfish": "shellfish|prawns?|shrimp|crab",
}


def restrictions(t):
    excluded = set()
    for key, alias in ALIASES.items():
        if re.search(
            rf"\b(?:no|without|avoid|allergic to|allergy to|skip|bina|exclude|can't eat) (?:any )?(?:{alias})\b|\b(?:{alias})[ -](?:free|allergy|nahi|mat)\b",
            t,
        ):
            excluded.add(key)
    if re.search(r"\b(?:no|without|allergic to|avoid)\b", t):
        # Keep exclusions joined by commas or 'and' in the same clause.
        for clause in re.findall(
            r"\b(?:no|without|allergic to|avoid) ([a-z_ ,\-]+)", t
        ):
            for key, alias in ALIASES.items():
                if re.search(rf"\b(?:{alias})\b", clause):
                    excluded.add(key)
    return sorted(excluded)


def local_plan(t):
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = (
        t.replace("biryanis", "biryani")
        .replace("dosas", "dosa")
        .replace(" teekhi", " teekha")
    )
    qty = re.search(
        r"\b(?:for|make it|isko|quantity|change to|order|add|get me) (one|two|three|four|ten|ek|do|teen|\d+)\b",
        t,
    )
    if qty and re.match(r"\s*(?:rupees|rs|ke andar|minutes)", t[qty.end() :]):
        qty = None
    if not qty:
        qty = re.match(r"(\d+|two|three|ek|do|teen)\s+(?!min|rupees|rs|ke)", t)
    words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "ten": 10,
        "ek": 1,
        "do": 2,
        "teen": 3,
    }
    n = words.get(qty[1], qty[1]) if qty else 1
    cap = (
        number(
            t,
            r"(?:under|below|within|budget(?: of)?|max|less than|up to|upto)\s*(?:rs\.?|₹)?\s*(\d+)\b(?!\s*min)",
        )
        or number(t, r"(\d+)\s*(?:rupees|rs|ke andar|se kam)")
        or number(t, r"₹\s*(\d+)")
    )
    eta = number(t, r"(\d+)\s*(?:mins?|minutes?)\b")
    diet = (
        "jain"
        if "jain" in t
        else "eggetarian"
        if "eggetarian" in t
        else "veg"
        if re.search(
            r"\bveg(etarian)?\b", t.replace("non-veg", "").replace("non veg", "")
        )
        else None
    )
    mild = bool(re.search(r"\b(mild|less spicy|not spicy|kam teekha|no spice)\b", t))
    hot = not mild and bool(re.search(r"\b(spicy|teekha|tikha|teekhi|chatpata)\b", t))
    cuisine = next(
        (
            s
            for s in [
                "south indian",
                "north indian",
                "chinese",
                "street food",
                "seafood",
                "healthy",
                "dessert",
            ]
            if s in t
        ),
        "",
    )
    if re.search(r"\b(sweet|sweets|meetha|mithai)\b", t):
        cuisine = "dessert"
    names = {d["name"].lower().split(" (")[0] for d in dishes.values()}
    names.update(
        [
            "biryani",
            "chicken biryani",
            "veg biryani",
            "dosa",
            "salad",
            "rice",
            "dal",
            "paneer",
            "idli",
            "noodles",
            "chicken",
            "fish",
            "prawn",
            "thali",
            "chaat",
            "brownie",
            "khichdi",
            "roll",
            "kulfi",
            "pizza",
            "burger",
            "pasta",
            "sushi",
            "momos",
        ]
    )
    query = next(
        (
            s
            for s in sorted(names, key=lambda x: (-len(x), x))
            if re.search(r"\b" + re.escape(s) + r"\b", t)
        ),
        "",
    )
    restaurant = re.search(r"\bfrom ([a-z ]+ \d+)\b", t)
    if restaurant:
        query = restaurant[1].strip()
    for r in restaurants.values():
        if re.search(r"\b" + re.escape(r["name"].lower()) + r"\b", t):
            query = r["name"].lower()
    light = bool(re.search(r"\b(light|halka|halki)\b", t))
    rating = re.search(r"(\d(?:\.\d)?)\+?\s*(?:stars?|rated)", t)
    meaningful = bool(
        query
        or cuisine
        or cap
        or eta
        or diet
        or hot
        or mild
        or light
        or rating
        or re.search(r"\b(lunch|dinner|breakfast|snack|meal|nashta|khana)\b", t)
    )
    return Plan(
        query=query,
        cuisine=cuisine,
        quantity=int(n),
        max_total=cap,
        max_eta=eta,
        exclude=restrictions(t),
        diet=diet,
        min_spice=4 if hot else 1,
        max_spice=2 if mild else 5,
        light=light,
        min_rating=float(rating[1]) if rating else 0,
        meaningful=meaningful,
    )


async def interpret(t, action):
    """Optional Groq tool calling. It may only propose filters, never order actions."""
    base = local_plan(t)
    key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")
    if not key or not model or action not in ("pick", "suggest", "swap"):
        return base, {"mode": "local", "usd": 0}
    spec = {
        "name": "plan_meal",
        "description": "Extract explicit food filters, leave defaults for unknowns. Query means dish or named restaurant only. Exclude only allergens "
        + ", ".join(sorted(ALLERGENS))
        + ". Set meaningful false for vague requests.",
        "parameters": Plan.model_json_schema(),
    }
    body = {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "user", "content": t}],
        "tools": [{"type": "function", "function": spec}],
        "tool_choice": {"type": "function", "function": {"name": "plan_meal"}},
    }
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=body,
                headers={"Authorization": "Bearer " + key},
            )
            response.raise_for_status()
            result = response.json()
        suggestion = Plan.model_validate_json(
            result["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
        )
        for field in (
            "query",
            "cuisine",
            "max_total",
            "max_eta",
            "diet",
            "light",
            "meaningful",
            "min_rating",
        ):
            if not getattr(base, field):
                setattr(base, field, getattr(suggestion, field))
        base.exclude = sorted(set(base.exclude + suggestion.exclude))
        if base.min_spice == 1 and base.max_spice == 5:
            base.min_spice, base.max_spice = suggestion.min_spice, suggestion.max_spice
        if base.quantity == 1:
            base.quantity = suggestion.quantity
        usage = result.get("usage", {})
        cost = None
        if os.getenv("INPUT_USD_MTOK") and os.getenv("OUTPUT_USD_MTOK") and usage:
            cost = (
                usage["prompt_tokens"] * float(os.environ["INPUT_USD_MTOK"])
                + usage["completion_tokens"] * float(os.environ["OUTPUT_USD_MTOK"])
            ) / 1e6
        return base, {"mode": "groq", "usd": cost, "tokens": usage.get("total_tokens")}
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        json.JSONDecodeError,
    ):
        return base, {"mode": "local fallback", "usd": None}
