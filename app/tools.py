"""Typed Streamable HTTP MCP interface. The SDK authenticates each request."""

import os
from typing import Literal

from fastapi import HTTPException
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel

from . import commerce as c
from .db import Diet, account, authenticate


class Verifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            uid = authenticate("Bearer " + token)
        except HTTPException:
            return None
        return AccessToken(token=token, client_id=uid, scopes=[])


url = os.getenv("PUBLIC_URL", "http://localhost:8000").rstrip("/")
mcp = FastMCP(
    "Twiggy",
    stateless_http=True,
    json_response=True,
    token_verifier=Verifier(),
    auth=AuthSettings(issuer_url=url, resource_server_url=url + "/mcp"),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["127.0.0.1:*", "localhost:*", url.split("//")[-1]],
        allowed_origins=["http://localhost:*", "http://127.0.0.1:*", url],
    ),
    instructions="Use only eligible dishes. Show preview, wait for explicit yes. If CONFIRM_AGAIN, ask again and use the NEW confirmation_id.",
)


def current():
    return account(get_access_token().client_id)


class Kitchen(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    lat: float
    lng: float
    rating: float
    is_open: bool
    open_hours: str
    price_band: int


class DishInfo(BaseModel):
    id: str
    restaurant_id: str
    restaurant: str
    cuisine: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta: int


class MenuDish(DishInfo):
    eligible: bool


class CartLine(DishInfo):
    quantity: int
    subtotal: int


class Results(BaseModel):
    restaurants: list[Kitchen]
    matches: list[DishInfo]
    total_matches: int


class Menu(BaseModel):
    restaurant: Kitchen
    dishes: list[MenuDish]


class Cart(BaseModel):
    items: list[CartLine]
    total: int
    eta: int
    over_budget: bool
    requires_extra_confirmation: bool


class Preview(Cart):
    address: str
    city: str
    confirmation_id: str
    expires_at: float
    second: bool


class Receipt(Cart):
    status: str
    address: str
    city: str
    order_id: str | None = None
    created: float | None = None
    confirmation_id: str | None = None
    expires_at: float | None = None
    second: bool = False


@mcp.tool()
def search_restaurants(
    query: str = "",
    cuisine: str = "",
    veg: bool | None = None,
    max_price: int | None = None,
    min_rating: float = 0,
    max_eta: int | None = None,
    min_spice: int = 1,
    max_spice: int = 5,
    diet: Diet | None = None,
    exclude: list[str] | None = None,
    restaurant_id: str = "",
    avoid: str = "",
    limit: int = 20,
) -> Results:
    """Open local restaurants with eligible dishes. Price per serving in INR, ETA in minutes."""
    args = locals().copy()
    args["exclude"] = exclude or []
    with current() as (_, user):
        return Results(**c.search(user, c.Filters(**args)))


@mcp.tool()
def get_menu(restaurant_id: str) -> Menu:
    """Full menu by restaurant ID. Only eligible items may be ordered."""
    with current() as (_, user):
        return Menu(**c.menu(user, restaurant_id))


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    mode: Literal["add", "set", "swap"] = "add",
    replace_id: str | None = None,
) -> Cart:
    """Add servings, set an absolute count (zero removes), or swap out replace_id."""
    with current() as (_, user):
        return Cart(
            **c.change(
                user,
                c.Item(
                    dish_id=dish_id, quantity=quantity, mode=mode, replace_id=replace_id
                ),
            )
        )


@mcp.tool()
def view_cart() -> Cart:
    """Show your current cart and total in INR."""
    with current() as (_, user):
        return Cart(**c.cart(user))


@mcp.tool()
def preview_order() -> Preview:
    """Issue a short-lived confirmation_id. Read back the cart and ask for yes."""
    with current() as (_, user):
        return Preview(**c.preview(user))


@mcp.tool()
def place_order(confirmation_id: str) -> Receipt:
    """Only after yes. On CONFIRM_AGAIN, ask a second time and use the new ID."""
    with current() as (db, user):
        return Receipt(**c.place(db, user, confirmation_id))


@mcp.tool()
def track_order(order_id: str) -> Receipt:
    """Get your order status."""
    with current() as (db, user):
        return Receipt(**c.track(db, user, order_id))


@mcp.tool()
def cancel_order(order_id: str) -> Receipt:
    """Cancel your placed or accepted order."""
    with current() as (db, user):
        return Receipt(**c.track(db, user, order_id, True))


transport = mcp.streamable_http_app()
