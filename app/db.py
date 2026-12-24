"""Storage, account identity and the immutable menu catalogue."""

import hashlib
import hmac
import json
import os
import secrets
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

import jwt
from dotenv import load_dotenv
from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import JSON, Float, String, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
CENTRES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Chennai": (13.0827, 80.2707),
    "Delhi": (28.6139, 77.209),
    "Pune": (18.5204, 73.8567),
    "Hyderabad": (17.385, 78.4867),
}
ALLERGENS = {"peanut", "tree_nut", "dairy", "soy", "gluten", "egg", "shellfish"}
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


def require(test, message, status=400):
    if not test:
        raise HTTPException(status, message)


def normalize(values):
    aliases = {
        "milk": "dairy",
        "peanuts": "peanut",
        "eggs": "egg",
        "tree_nuts": "tree_nut",
        "soya": "soy",
    }
    items = {s.strip().lower().replace(" ", "_").replace("-", "_") for s in values}
    return sorted({aliases.get(a, a) for a in items})


class Profile(BaseModel):
    city: str = "Bengaluru"
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: int = Field(500, ge=1, le=100000)
    address: str = Field("City centre", min_length=1, max_length=200)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def city_name(cls, v):
        v = v.strip().title()
        if v not in CENTRES:
            raise ValueError("Choose a supported city")
        return v

    @field_validator("allergens")
    @classmethod
    def canonical(cls, v):
        values = normalize(v)
        if set(values) - ALLERGENS:
            raise ValueError("Unsupported allergen. Check the catalogue labels.")
        return values

    @model_validator(mode="after")
    def coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Supply both coordinates")
        return self


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: uuid4().hex)
    email: Mapped[str | None] = mapped_column(unique=True)
    password: Mapped[str | None]
    profile: Mapped[dict] = mapped_column(JSON)
    # Cart maps dish ids to counts. Each mutation replaces the entire small map.
    cart: Mapped[dict] = mapped_column(JSON, default=dict)
    preview: Mapped[dict] = mapped_column(JSON, default=dict)
    pending: Mapped[str | None]
    invite: Mapped[str | None] = mapped_column(unique=True)
    invite_until: Mapped[float] = mapped_column(Float, default=0)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: uuid4().hex)
    owner: Mapped[str] = mapped_column(String, index=True)
    created: Mapped[float] = mapped_column(Float, default=time.time)
    snapshot: Mapped[dict] = mapped_column(JSON)
    cancelled: Mapped[bool] = mapped_column(default=False)


class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///twiggy.db"), pool_pre_ping=True
)
restaurants = {}
dishes = {}
secret = os.getenv("JWT_SECRET")


def init():
    global secret
    if not secret:
        key = ROOT / ".local-key"
        if not key.exists():
            with os.fdopen(
                os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as f:
                f.write(secrets.token_urlsafe(48))
        secret = key.read_text().strip()
    if len(secret) < 32:
        raise RuntimeError("Use at least 32 random characters in JWT_SECRET")
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        for model, lookup in [(Restaurant, restaurants), (Dish, dishes)]:
            if not db.scalar(select(model.id).limit(1)):
                rows = json.loads(
                    (ROOT / "data" / (model.__tablename__ + ".json")).read_text(
                        encoding="utf-8"
                    )
                )
                db.add_all(model(id=row["id"], data=row) for row in rows)
            for row in db.scalars(select(model)):
                # Free-form descriptions never reach tools, the agent or the client.
                lookup[row.id] = {
                    k: v for k, v in row.data.items() if k != "description"
                }


def password_hash(value, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        value.encode(), salt=salt.encode(), n=2**15, r=8, p=1, maxmem=64 * 1024**2
    )
    return salt + "." + digest.hex()


def verify_password(value, stored):
    return hmac.compare_digest(stored, password_hash(value, stored.split(".")[0]))


def token_for(user):
    return {
        "token": jwt.encode(
            {"sub": user.id, "exp": int(time.time()) + 86400, "iss": "twiggy"},
            secret,
            algorithm="HS256",
        )
    }


def authenticate(header):
    scheme, _, token = (header or "").partition(" ")
    require(scheme.lower() == "bearer", "Bearer token required", 401)
    try:
        return jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer="twiggy",
            options={"require": ["exp", "sub"]},
        )["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired token")


@contextmanager
def account(uid=None, invite=None):
    """Serialize per-user writes, including simultaneous checkout attempts."""
    with Session(engine) as db, db.begin():
        if engine.dialect.name == "sqlite":
            db.execute(text("BEGIN IMMEDIATE"))
        predicate = User.invite == invite if invite else User.id == uid
        user = db.scalar(select(User).where(predicate).with_for_update())
        require(user, "Account or invite not found", 404)
        if invite:
            require(user.invite_until > time.time(), "Invite expired", 410)
        yield db, user
