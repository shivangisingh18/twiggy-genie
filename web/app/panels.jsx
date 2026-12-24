import { useState, useEffect } from "react";
import {
  Plus,
  Minus,
  Search,
  Check,
  Star,
  Clock3,
  Share2,
  ArrowRight,
  Trash2,
  Copy,
  UserRound,
} from "lucide-react";
import { Bag } from "./art";
import { api } from "./client";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
export const diets = {
  veg: "Vegetarian",
  jain: "Jain",
  eggetarian: "Eggetarian",
  nonveg: "Non-veg",
};
const allergens = [
  "dairy",
  "egg",
  "gluten",
  "peanut",
  "shellfish",
  "soy",
  "tree_nut",
];

export function Profile({ me, refresh, close, notify, logout }) {
  const [p, set] = useState(me.profile);
  const [tab, tabSet] = useState("profile");
  const [busy, loading] = useState(false);
  function edit(key, value) {
    set((old) => ({ ...old, [key]: value }));
  }
  async function submit(e) {
    e.preventDefault();
    loading(true);
    const form = new FormData(e.target);
    const profile = {
      ...p,
      lat: p.lat === "" ? null : p.lat,
      lng: p.lng === "" ? null : p.lng,
    };
    try {
      if (tab === "profile") await api("me", profile, { method: "PUT" });
      else {
        const resp = await api(tab, {
          email: form.get("email"),
          password: form.get("password"),
          profile,
        });
        localStorage.setItem("twiggy-token", resp.token);
      }
      await refresh();
      close();
      notify("Profile loaded");
    } catch (err) {
      notify(err.message);
    } finally {
      loading(false);
    }
  }
  return (
    <>
      <h2>{me.email || "Your profile"}</h2>
      {!me.email && (
        <nav className="tabs">
          {["profile", "login", "signup"].map((k, i) => (
            <button
              key={k}
              className={tab === k ? "on" : ""}
              onClick={() => tabSet(k)}
            >
              {["Guest", "Log in", "Sign up"][i]}
            </button>
          ))}
        </nav>
      )}
      <form onSubmit={submit} className="stack">
        {tab !== "profile" && (
          <>
            <label>
              Email
              <input type="email" name="email" required />
            </label>
            <label>
              Password
              <input
                type="password"
                minLength="8"
                placeholder="8+ characters"
                name="password"
                required
              />
            </label>
          </>
        )}
        {tab !== "login" && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <label>
                City
                <select
                  value={p.city}
                  onChange={(e) =>
                    set({
                      ...p,
                      city: e.target.value,
                      lat: null,
                      lng: null,
                      address: "City centre",
                    })
                  }
                >
                  {cities.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label>
                Diet
                <select
                  value={p.diet}
                  onChange={(e) => edit("diet", e.target.value)}
                >
                  {Object.entries(diets).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              Delivery address
              <input
                required
                value={p.address}
                onChange={(e) => edit("address", e.target.value)}
              />
            </label>
            <details>
              <summary>Delivery coordinates · optional</summary>
              <p>City centre is used for ETA unless both are set.</p>
              <div className="flex gap-3">
                {["lat", "lng"].map((k) => (
                  <input
                    aria-label={k}
                    key={k}
                    placeholder={k}
                    type="number"
                    step="any"
                    value={p[k] ?? ""}
                    onChange={(e) => edit(k, e.target.value)}
                  />
                ))}
              </div>
            </details>
            <label>
              Default budget (₹)
              <input
                required
                type="number"
                min={1}
                value={p.budget}
                onChange={(e) => edit("budget", e.target.value)}
              />
            </label>
            <fieldset>
              <legend>Exclude allergens</legend>
              <div className="flex flex-wrap gap-2 mt-2">
                {allergens.map((a) => (
                  <button
                    type="button"
                    key={a}
                    aria-pressed={p.allergens.includes(a)}
                    className={
                      "tag " + (p.allergens.includes(a) ? "active" : "")
                    }
                    onClick={() =>
                      edit(
                        "allergens",
                        p.allergens.includes(a)
                          ? p.allergens.filter((x) => x !== a)
                          : [...p.allergens, a],
                      )
                    }
                  >
                    {p.allergens.includes(a) && <Check size={14} />}
                    {a.replace("_", " ")}
                  </button>
                ))}
              </div>
            </fieldset>
            <small>
              {tab === "signup"
                ? "Signing up starts a new cart."
                : "Saving clears the current cart and group link."}
            </small>
          </>
        )}
        <button className="primary" disabled={busy}>
          {tab === "profile"
            ? "Save preferences"
            : tab === "signup"
              ? "Create account"
              : "Log in"}
        </button>
        {me.email && (
          <button type="button" onClick={logout}>
            Log out
          </button>
        )}
      </form>
    </>
  );
}

export function Dish({ d, add }) {
  return (
    <div className="dish">
      <div className="min-w-0 flex-1">
        <strong>
          <i className={d.veg_type} /> {d.name}
        </strong>
        <p>
          {d.restaurant} · ₹{d.price}
        </p>
        <small className="flex gap-1 items-center">
          <Star size={13} fill="#edab28" color="#edab28" />
          {d.rating} · <Clock3 size={13} />
          {d.eta} min · Spice {d.spice_level}/5
        </small>
        {d.allergens.length > 0 && (
          <small>Contains {d.allergens.join(", ").replaceAll("_", " ")}</small>
        )}
      </div>
      <button
        aria-label={"Add " + d.name}
        className="add"
        onClick={() => add(d)}
      >
        <Plus size={19} />
      </button>
    </div>
  );
}

export function Browse({ invite, add, notify, cart }) {
  const [query, search] = useState("");
  const [data, show] = useState(null);
  const [group, setGroup] = useState(null);
  const [tick, setTick] = useState(0);
  const [cuisine, pick] = useState("");
  useEffect(() => {
    let live = true;
    async function load() {
      try {
        const result = invite
          ? await api("group?query=" + encodeURIComponent(query), null, {
              headers: { "X-Invite": invite },
            })
          : await api(
              "restaurants?limit=80&query=" +
                encodeURIComponent(query) +
                "&cuisine=" +
                encodeURIComponent(cuisine) +
                "&restaurant_id=" +
                (cart?.items[0]?.restaurant_id || ""),
            );
        if (live) {
          show(result.matches);
          setGroup(result.cart);
        }
      } catch (e) {
        if (live) {
          notify(e.message);
          show([]);
        }
      }
    }
    const timer = setTimeout(load, 180);
    const refresh = invite ? setInterval(load, 5000) : null;
    return () => {
      live = false;
      clearTimeout(timer);
      clearInterval(refresh);
    };
  }, [query, tick, cuisine, cart?.items[0]?.restaurant_id, invite]);
  async function choose(d) {
    if (!invite) {
      add(d);
      return;
    }
    try {
      await api(
        "group",
        { dish_id: d.id },
        { headers: { "X-Invite": invite } },
      );
      setTick((x) => x + 1);
      notify("Added to the group cart");
    } catch (err) {
      notify(err.message);
    }
  }
  return (
    <>
      <h2>{invite ? "Join the table" : "Explore dishes"}</h2>
      <p>
        {invite
          ? "The host’s filters apply. Check the ingredients before adding. Only the host can order."
          : cart?.items.length
            ? "More from " + cart.items[0].restaurant
            : "Open kitchens matching your profile"}
      </p>
      {group && (
        <div className="callout">
          <b>Group cart · ₹{group.total}</b>
          {group.items.map((d) => (
            <p key={d.id}>
              {d.quantity} × {d.name}
            </p>
          ))}
        </div>
      )}
      <div className="search">
        <Search size={18} />
        <input
          placeholder="Dish or restaurant"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </div>
      {!invite && (
        <select
          aria-label="Cuisine"
          value={cuisine}
          onChange={(e) => pick(e.target.value)}
        >
          <option value="">All cuisines</option>
          {[
            "South Indian",
            "North Indian",
            "Street Food",
            "Healthy",
            "Chinese",
            "Biryani",
            "Seafood",
            "Desserts",
          ].map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      )}
      <div className="mt-3">
        {!data ? (
          <p>Checking menus…</p>
        ) : !data.length ? (
          <p>No matches here. Try a different search.</p>
        ) : (
          data.map((d) => <Dish key={d.id} d={d} add={choose} />)
        )}
      </div>
    </>
  );
}

export function Cart({ cart, change, open, send, busy, clear, profile }) {
  return (
    <aside>
      <div className="cartTitle">
        <h2>
          Your cart{" "}
          <span>{cart.items.reduce((s, d) => s + d.quantity, 0)}</span>
        </h2>
        <button
          title="Start a group order"
          aria-label="Share cart"
          onClick={() => open("share")}
        >
          <Share2 size={18} />
        </button>
      </div>
      {!cart.items.length ? (
        <div className="empty">
          <Bag />
          <strong>Your cart is empty</strong>
          <p>
            Ask Genie for a pick or explore
            <br /> nearby kitchens.
          </p>
          <button className="reviewButton" onClick={() => open("browse")}>
            Browse menu <ArrowRight size={16} />
          </button>
        </div>
      ) : (
        <div className="basket">
          <b>{cart.items[0].restaurant}</b>
          <p>
            {cart.eta} min · {profile.city}
          </p>
          {cart.items.map((d) => (
            <div className="line" key={d.id}>
              <strong>
                <i className={d.veg_type} /> {d.name}
              </strong>
              <div className="flex justify-between items-center mt-2">
                <div className="qty">
                  <button
                    disabled={busy}
                    aria-label="Decrease"
                    onClick={() => change(d, d.quantity - 1)}
                  >
                    <Minus size={14} />
                  </button>
                  {d.quantity}
                  <button
                    disabled={busy}
                    aria-label="Increase"
                    onClick={() => change(d, d.quantity + 1)}
                  >
                    <Plus size={14} />
                  </button>
                </div>
                ₹{d.subtotal}
              </div>
            </div>
          ))}
          <div className="flex justify-between py-3 font-bold">
            <span>Total</span>₹{cart.total}
          </div>
          {cart.over_budget && (
            <p className="warning">
              Above your ₹{profile.budget} default budget
            </p>
          )}
          <button
            className="primary"
            disabled={busy}
            onClick={() => send("Preview order")}
          >
            Review order <ArrowRight size={17} />
          </button>
          <button className="clear" onClick={clear} disabled={busy}>
            <Trash2 size={14} /> Clear cart
          </button>
        </div>
      )}
      <button className="pref" onClick={() => open("profile")}>
        <UserRound size={17} />
        <span>
          {diets[profile.diet]} · ₹{profile.budget} budget
        </span>
        <span className="ml-auto">Edit</span>
      </button>
    </aside>
  );
}

export function Share({ notify }) {
  const [link, set] = useState("");
  async function share() {
    try {
      const res = await api("cart/share", {});
      set(location.origin + "/#group=" + res.invite);
    } catch (e) {
      notify(e.message);
    }
  }
  return (
    <div className="stack">
      <h2>Order together</h2>
      <p>
        Anyone with this link can see the cart and add items for 30 minutes.
        Only you can check out. Creating a new link revokes the previous one.
      </p>
      {link && (
        <>
          <input
            aria-label="Invite link"
            value={link}
            readOnly
            onFocus={(e) => e.target.select()}
          />
          <button
            className="reviewButton"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(link);
                notify("Link copied");
              } catch {
                notify("Select and copy the link above");
              }
            }}
          >
            <Copy size={17} /> Copy link
          </button>
        </>
      )}
      <button className="primary" onClick={share}>
        Create new link
      </button>
      <button
        onClick={async () => {
          try {
            await api("cart/share", null, { method: "DELETE" });
            set("");
            notify("Sharing stopped");
          } catch (e) {
            notify(e.message);
          }
        }}
      >
        Stop sharing
      </button>
    </div>
  );
}
