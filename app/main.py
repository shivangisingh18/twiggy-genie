import asyncio
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Query
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.routing import Route

from . import agent, db, tools
from . import commerce as c
from .db import Profile, User, account, require


@asynccontextmanager
async def lifespan(app):
    db.init()
    async with tools.mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Commerce", lifespan=lifespan)
app.router.routes.append(Route("/mcp", tools.transport))


def identity(authorization: str = Header("")):
    return db.authenticate(authorization)


Uid = Annotated[str, Depends(identity)]


class Credentials(BaseModel):
    email: str = Field(
        min_length=5, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=8, max_length=128)


class Signup(Credentials):
    profile: Profile = Field(default_factory=Profile)


class Confirmation(BaseModel):
    confirmation_id: str


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.get("/health")
def health():
    return {
        "restaurants": len(db.restaurants),
        "dishes": len(db.dishes),
        "planner": "groq"
        if os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL")
        else "local",
    }


def create(profile, credentials=None):
    with Session(db.engine) as s:
        u = User(profile=profile.model_dump())
        if credentials:
            u.email = credentials.email.lower()
            u.password = db.password_hash(credentials.password)
        s.add(u)
        try:
            s.commit()
        except IntegrityError:
            require(False, "Email already registered", 409)
        return db.token_for(u)


@app.post("/api/eval/token")
def eval_token(profile: Profile):
    return create(profile)


@app.post("/api/signup")
def signup(data: Signup):
    return create(data.profile, data)


@app.post("/api/login")
def login(data: Credentials):
    with Session(db.engine) as s:
        user = s.scalar(select(User).where(User.email == data.email.lower()))
        require(
            user and db.verify_password(data.password, user.password),
            "Invalid credentials",
            401,
        )
        return db.token_for(user)


@app.get("/api/me")
def me(uid: Uid):
    with account(uid) as (_, u):
        return {"profile": u.profile, "email": u.email, "filters": u.preferences}


@app.put("/api/me")
def update(uid: Uid, profile: Profile):
    with account(uid) as (_, u):
        u.profile = profile.model_dump()
        u.cart = {}
        u.preferences = {}
        u.invite = None
        c.invalidate(u)
        return u.profile


@app.get("/api/restaurants")
def search(uid: Uid, filters: Annotated[c.Filters, Query()]):
    with account(uid) as (_, u):
        return c.search(u, filters)


@app.get("/api/restaurants/{rid}/menu")
def menu(uid: Uid, rid: str):
    with account(uid) as (_, u):
        return c.menu(u, rid)


@app.get("/api/cart")
def cart(uid: Uid):
    with account(uid) as (_, u):
        return c.cart(u)


@app.post("/api/cart")
def change(uid: Uid, item: c.Item):
    with account(uid) as (_, u):
        return c.change(u, item)


@app.delete("/api/cart")
def clear(uid: Uid):
    with account(uid) as (_, u):
        u.cart = {}
        u.preferences = {}
        c.invalidate(u)
        return c.cart(u)


@app.post("/api/cart/share")
def share(uid: Uid):
    with account(uid) as (_, u):
        u.invite = secrets.token_urlsafe(24)
        u.invite_until = time.time() + 1800
        return {"invite": u.invite}


@app.delete("/api/cart/share")
def revoke(uid: Uid):
    with account(uid) as (_, u):
        u.invite = None
        return {"revoked": True}


@app.get("/api/group")
def group(x_invite: Annotated[str, Header(min_length=20)], query: str = ""):
    with account(invite=x_invite) as (_, u):
        rid = next(iter(u.cart), None)
        results = c.search(
            u,
            c.Filters(
                query=query,
                restaurant_id=db.dishes[rid]["restaurant_id"] if rid else "",
                limit=60,
            ),
        )
        return {"matches": results["matches"], "cart": c.cart(u)}


@app.post("/api/group")
def contribute(x_invite: Annotated[str, Header(min_length=20)], item: c.Item):
    require(item.mode == "add", "Guests may only add items", 403)
    with account(invite=x_invite) as (_, u):
        return c.change(u, item)


@app.post("/api/orders/preview")
def preview(uid: Uid):
    with account(uid) as (_, u):
        return c.preview(u)


@app.post("/api/orders")
def place(uid: Uid, data: Confirmation):
    with account(uid) as (s, u):
        return c.place(s, u, data.confirmation_id)


@app.get("/api/orders")
def orders(uid: Uid):
    with account(uid) as (s, u):
        return c.orders(s, u)


@app.get("/api/orders/{oid}")
def track(uid: Uid, oid: str):
    with account(uid) as (s, u):
        return c.track(s, u, oid)


@app.post("/api/orders/{oid}/cancel")
def cancel(uid: Uid, oid: str):
    with account(uid) as (s, u):
        return c.track(s, u, oid, True)


@app.get("/api/events")
async def events(uid: Uid):
    async def watch():
        last = None
        for _ in range(1800):
            snapshot = await asyncio.to_thread(
                lambda: {"orders": orders(uid), "cart": cart(uid)}
            )
            if snapshot != last:
                yield "data: " + json.dumps(snapshot) + "\n\n"
                last = snapshot
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        watch(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.post("/api/chat/reset")
def reset_chat(uid: Uid):
    with account(uid) as (_, u):
        if not u.cart:
            u.preferences = {}
        c.invalidate(u)
        return {"reset": True}


@app.post("/api/chat")
async def chat(uid: Uid, data: Message, authorization: str = Header()):
    return StreamingResponse(
        agent.stream(uid, authorization, data.text),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


web = db.ROOT / "web" / "out"
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
