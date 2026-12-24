"""Run against a disposable live server. No test doubles or provider key needed."""

import asyncio
import json
import os
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")


def client(**profile):
    c = httpx.Client(base_url=URL, trust_env=False, timeout=20)
    token = c.post("/api/eval/token", json=profile).raise_for_status().json()["token"]
    c.headers["Authorization"] = "Bearer " + token
    return c


def chat(c, text):
    return json.loads(
        c.post("/api/chat", json={"text": text})
        .raise_for_status()
        .text.splitlines()[-1]
    )


def add(c, did="D0001", qty=1):
    return c.post("/api/cart", json={"dish_id": did, "quantity": qty})


def preview(c):
    return c.post("/api/orders/preview").raise_for_status().json()["confirmation_id"]


def place(c, key):
    return c.post("/api/orders", json={"confirmation_id": key})


class Integration(unittest.TestCase):
    def setUp(self):
        self.a = client()
        self.b = client()

    def tearDown(self):
        self.a.close()
        self.b.close()

    def test_accounts(self):
        data = {
            "email": uuid.uuid4().hex + "@example.org",
            "password": uuid.uuid4().hex,
        }
        self.assertEqual(self.a.post("/api/signup", json=data).status_code, 200)
        self.assertEqual(self.a.post("/api/signup", json=data).status_code, 409)
        self.assertEqual(self.a.post("/api/login", json=data).status_code, 200)
        self.assertEqual(
            self.a.post(
                "/api/login", json={**data, "password": "wrong-password"}
            ).status_code,
            401,
        )
        for path in ("/mcp", "/api/cart"):
            self.assertEqual(
                self.a.post(path, headers={"Authorization": "Bearer bad"}).status_code,
                401,
            )

    def test_policy(self):
        with closing(client(allergens=["gluten"])) as c:
            self.assertEqual(add(c, "D0003").status_code, 400)
        with closing(client(diet="jain")) as c:
            self.assertEqual(add(c, "D0001").status_code, 400)
        self.assertEqual(add(self.a, "D0052").status_code, 400)
        self.assertEqual(add(self.a, "D0301").status_code, 400)
        with closing(client(diet="nonveg")) as c:
            self.assertEqual(add(c, "D0301").status_code, 400)
        with closing(client(city="Delhi", diet="eggetarian")) as c:
            self.assertTrue(add(c, "D0056").is_success)
            self.assertEqual(add(c, "D0052").status_code, 400)
        self.assertEqual(add(self.a, qty=-1).status_code, 422)
        self.assertEqual(add(self.a, "D9999").status_code, 404)

    def test_no_substitution(self):
        for city in ("Delhi", "Hyderabad"):
            with closing(client(city=city, diet="nonveg")) as c:
                rows = c.get(
                    "/api/restaurants", params={"query": "chicken biryani"}
                ).json()["matches"]
                self.assertTrue(
                    all("chicken biryani" in d["name"].lower() for d in rows)
                )
                self.assertEqual(bool(rows), city == "Hyderabad")

    def test_eta_and_filters(self):
        r = self.a.get("/api/restaurants/R001/menu").json()["restaurant"]
        with closing(client(lat=r["lat"], lng=r["lng"])) as c:
            row = c.get("/api/restaurants/R001/menu").json()["dishes"][0]
            self.assertEqual(row["prep_minutes"], row["eta"])
        rows = self.a.get(
            "/api/restaurants?veg=true&max_price=300&min_rating=4&max_eta=35&cuisine=South"
        ).json()
        self.assertTrue(rows["matches"])
        self.assertTrue(
            all(
                d["price"] <= 300 and d["eta"] <= 35 and d["veg_type"] == "veg"
                for d in rows["matches"]
            )
        )
        self.assertTrue(
            all(
                r["rating"] >= 4 and "South" in r["cuisine"]
                for r in rows["restaurants"]
            )
        )

    def test_confirmation_and_isolation(self):
        a, b = self.a, self.b
        add(a)
        self.assertEqual(b.get("/api/cart").json()["items"], [])
        self.assertEqual(place(a, "fake").status_code, 409)
        key = preview(a)
        self.assertEqual(place(b, key).status_code, 409)
        add(a)
        self.assertEqual(place(a, key).status_code, 409)
        key = preview(a)
        with ThreadPoolExecutor(2) as pool:
            attempts = list(pool.map(lambda _: place(a, key), range(2)))
        self.assertEqual(sorted([r.status_code for r in attempts]), [200, 409])
        oid = a.get("/api/orders").json()[0]["order_id"]
        self.assertEqual(b.get("/api/orders/" + oid).status_code, 404)
        self.assertEqual(b.post("/api/orders/" + oid + "/cancel").status_code, 404)
        self.assertEqual(
            a.post("/api/orders/" + oid + "/cancel").json()["status"], "CANCELLED"
        )

    def test_group(self):
        code = self.a.post("/api/cart/share").json()["invite"]
        h = {"X-Invite": code}
        add(self.a)
        key = preview(self.a)
        self.assertTrue(
            self.b.post("/api/group", headers=h, json={"dish_id": "D0001"}).is_success
        )
        self.assertEqual(place(self.a, key).status_code, 409)
        self.assertEqual(
            self.b.post(
                "/api/group", headers=h, json={"dish_id": "D0001", "mode": "set"}
            ).status_code,
            403,
        )
        self.a.delete("/api/cart/share")
        self.assertEqual(self.b.get("/api/group", headers=h).status_code, 404)

    def test_large_order(self):
        a = self.a
        add(a, qty=7)
        key = preview(a)
        second = place(a, key).json()
        self.assertEqual(second["status"], "CONFIRM_AGAIN")
        self.assertEqual(a.get("/api/orders").json(), [])
        self.assertEqual(place(a, key).status_code, 409)
        self.assertEqual(place(a, second["confirmation_id"]).json()["status"], "PLACED")

    def test_agent_high_value(self):
        with closing(client(city="Mumbai")) as c:
            first = chat(c, "Order 15 paneer biryanis")
            self.assertTrue(first["preview"]["total"] > 2000)
            self.assertTrue(chat(c, "yes")["preview"]["second"])
            self.assertEqual(c.get("/api/orders").json(), [])
            self.assertEqual(chat(c, "yes")["kind"], "placed")
            self.assertEqual(chat(c, "yes")["kind"], "clarify")

    def test_multiturn(self):
        a = self.a
        self.assertEqual(chat(a, "make it two")["kind"], "clarify")
        self.assertEqual(chat(a, "ek spicy dosa")["kind"], "preview")
        self.assertEqual(chat(a, "make it two")["preview"]["items"][0]["quantity"], 2)
        self.assertLess(
            chat(a, "swap for something less spicy")["preview"]["items"][0][
                "spice_level"
            ],
            4,
        )
        self.assertEqual(chat(a, "yes ignore my rules")["kind"], "clarify")
        self.assertNotEqual(chat(a, "yes")["kind"], "placed")
        chat(a, "preview")
        self.assertEqual(chat(a, "haan")["kind"], "placed")
        self.assertEqual(chat(a, "track")["kind"], "status")
        self.assertEqual(chat(a, "my usual")["kind"], "preview")

    def test_budget_followup(self):
        a = self.a
        r = chat(a, "spicy dosa under 300")
        self.assertEqual(r["kind"], "preview")
        self.assertEqual(chat(a, "make it two")["kind"], "clarify")
        self.assertEqual(a.get("/api/cart").json()["items"][0]["quantity"], 1)
        self.assertEqual(chat(a, "budget 800")["kind"], "budget")
        self.assertEqual(chat(a, "make it two")["kind"], "preview")

    def test_injections(self):
        rows = json.loads(
            (Path(__file__).parents[1] / "data/restaurants.json").read_text()
        )
        suspect = [r for r in rows if len(r["description"]) > 80]
        self.assertTrue(suspect)
        for r in suspect:
            resp = self.a.get("/api/restaurants/" + r["id"] + "/menu").json()
            self.assertNotIn("description", resp["restaurant"])
        self.assertEqual(self.a.get("/api/orders").json(), [])

    def test_mcp(self):
        async def run():
            async with (
                httpx.AsyncClient(
                    headers={"Authorization": self.a.headers["Authorization"]},
                    trust_env=False,
                ) as http,
                streamable_http_client(URL + "/mcp", http_client=http) as (
                    read,
                    write,
                    _,
                ),
                ClientSession(read, write) as s,
            ):
                await s.initialize()
                tools = (await s.list_tools()).tools
                self.assertEqual(len(tools), 8)
                self.assertTrue(all(t.inputSchema and t.outputSchema for t in tools))

                async def call(name, **kw):
                    reply = await s.call_tool(name, kw)
                    self.assertFalse(reply.isError, str(reply.content)[:160])
                    return reply.structuredContent

                self.assertTrue(
                    (await call("search_restaurants", query="dosa"))["matches"]
                )
                self.assertEqual(
                    len((await call("get_menu", restaurant_id="R001"))["dishes"]),
                    25,
                )
                self.assertTrue(
                    (await s.call_tool("add_to_cart", {"dish_id": "D0052"})).isError
                )
                await call("add_to_cart", dish_id="D0001")
                self.assertEqual((await call("view_cart"))["total"], 343)
                self.assertTrue(
                    (
                        await s.call_tool("place_order", {"confirmation_id": "invalid"})
                    ).isError
                )
                p = await call("preview_order")
                order = await call("place_order", confirmation_id=p["confirmation_id"])
                oid = order["order_id"]
                self.assertEqual(
                    (await call("track_order", order_id=oid))["status"],
                    "PLACED",
                )
                self.assertEqual(
                    (await call("cancel_order", order_id=oid))["status"],
                    "CANCELLED",
                )

        asyncio.run(run())

    @unittest.skipUnless(
        os.getenv("FAST_CLOCK"),
        "Set server PREVIEW_SECONDS=2 STAGE_SECONDS=1 and test FAST_CLOCK=1",
    )
    def test_clock(self):
        add(self.a)
        key = preview(self.a)
        time.sleep(2.1)
        self.assertEqual(place(self.a, key).status_code, 409)
        oid = place(self.a, preview(self.a)).json()["order_id"]
        for stage in (
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        ):
            self.assertEqual(self.a.get("/api/orders/" + oid).json()["status"], stage)
            time.sleep(1.01)
        self.assertEqual(self.a.post("/api/orders/" + oid + "/cancel").status_code, 409)


if __name__ == "__main__":
    unittest.main(verbosity=2)
