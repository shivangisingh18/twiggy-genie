"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  ChevronDown,
  ChevronRight,
  Check,
  MapPin,
  Mic,
  Plus,
  ShoppingBag,
  ReceiptText,
  X,
  Compass,
  AudioLines,
  LoaderCircle,
  ShieldCheck,
  UserRound,
  Terminal,
  MessageCircle,
} from "lucide-react";
import { Art, Genie } from "./art";
import { api, readLines } from "./client";
import { Browse, Profile, Cart, Dish, Share } from "./panels";

const stages = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
const emptyCart = { items: [], total: 0 };
const prompts = [
  ["Something spicy", "Under ₹300", "Order something spicy under ₹300"],
  ["In a hurry", "Within 30 min", "Find a meal within 30 minutes"],
  ["Keep it light", "A lighter meal", "Suggest a light lunch"],
  ["Sweet tooth", "Desserts under ₹200", "Show desserts under ₹200"],
];

function Welcome({ send, usual, hour }) {
  const meal =
    hour < 11
      ? "breakfast"
      : hour < 16
        ? "lunch"
        : hour < 19
          ? "snack"
          : "dinner";
  return (
    <section className="welcome">
      <Genie />
      <h1>
        What are you <em>craving?</em>
      </h1>
      <p>Tell me your mood, budget or favourite dish.</p>
      <div className="suggest">
        {prompts.map(([title, sub, msg], i) => (
          <button
            key={title}
            onClick={() => send(i === 2 ? "Suggest a light " + meal : msg)}
          >
            <Art type={i} />
            <span>
              <strong>{title}</strong>
              <small>{i === 2 ? "A lighter " + meal : sub}</small>
            </span>
            <ChevronRight size={17} />
          </button>
        ))}
      </div>
      {usual && (
        <button className="repeat" onClick={() => send("My usual")}>
          Your usual from {usual.items[0].restaurant}?{" "}
          <ChevronRight size={16} />
        </button>
      )}
    </section>
  );
}

function Order({ order, cancel }) {
  const step = stages.indexOf(order.status);
  return (
    <div className="order">
      <div className="flex justify-between gap-4">
        <strong>{order.items[0].restaurant}</strong>
        <b>₹{order.total}</b>
      </div>
      <small>
        {order.items.map((d) => d.quantity + " × " + d.name).join(", ")}
      </small>
      <div className="steps">
        {stages.map((s, i) => (
          <i key={s} className={i <= step ? "done" : ""} />
        ))}
      </div>
      <div className="flex justify-between">
        <span className="capitalize">
          {order.status.toLowerCase().replaceAll("_", " ")}
        </span>
        {step >= 0 && step < 2 && (
          <button onClick={() => cancel(order)}>Cancel order</button>
        )}
      </div>
    </div>
  );
}

function Bubble({ msg, latest, send, add }) {
  return (
    <div className="turn">
      <div className="question">{msg.question}</div>
      <div className="reply">
        <Genie size={30} />
        <div className="flex-1 min-w-0">
          <b>Genie</b>
          {msg.tools.length > 0 && (
            <details className="tools">
              <summary>
                <Terminal size={14} />
                {msg.tools.length} tool call{msg.tools.length > 1 ? "s" : ""}{" "}
                <ChevronDown size={13} />
              </summary>
              {msg.usage && <small>Planner · {msg.usage.mode}</small>}
              {msg.tools.map((t, i) => (
                <div key={i}>
                  <span>
                    {t.ok ? "✓" : "×"} {t.name}{" "}
                    {t.matches != null ? "· " + t.matches + " matches" : ""}
                  </span>{" "}
                  {t.ms} ms
                </div>
              ))}
            </details>
          )}
          <div aria-live="polite">{msg.text || "Checking…"}</div>
          {msg.choices?.map((d) => (
            <Dish key={d.id} d={d} add={add} />
          ))}
          {latest && msg.kind === "preview" && (
            <div className="flex gap-2 mt-3">
              <button className="primary" onClick={() => send("Yes")}>
                <Check size={16} />
                {msg.preview.second ? "Yes, confirm again" : "Yes, confirm"}
              </button>
              <button className="reviewButton" onClick={() => send("No")}>
                No
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Modal({ children, close }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="modal">
        <button aria-label="Close" className="close" onClick={close}>
          <X size={20} />
        </button>
        {children}
      </div>
    </dialog>
  );
}

export default function Home() {
  const [me, setMe] = useState(null),
    [cart, setCart] = useState(emptyCart),
    [orders, setOrders] = useState([]);
  const [modal, open] = useState(""),
    [invite, setInvite] = useState("");
  const [msg, notice] = useState(""),
    [input, edit] = useState(""),
    [busy, working] = useState(false);
  const [messages, setMessages] = useState([]),
    [mic, listening] = useState(false);
  const [hour, setHour] = useState(12);
  const end = useRef(null),
    timer = useRef(null),
    started = useRef(false),
    speech = useRef(null);
  function notify(s) {
    notice(s);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => notice(""), 3800);
  }
  const close = () => open("");
  async function refresh() {
    try {
      if (!localStorage.getItem("twiggy-token")) {
        const data = await api("eval/token", {
          city: "Bengaluru",
          diet: "veg",
          budget: 500,
        });
        localStorage.setItem("twiggy-token", data.token);
      }
      const account = await api("me");
      setMe(account);
      setCart(await api("cart"));
      setOrders(await api("orders"));
      setMessages([]);
    } catch (err) {
      if (!localStorage.getItem("twiggy-token")) {
        setMe(null);
      }
      notify(err.message);
    }
  }
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    setHour(
      Number(
        new Intl.DateTimeFormat("en-GB", {
          hour: "2-digit",
          timeZone: "Asia/Kolkata",
        }).format(new Date()),
      ),
    );
    const code = new URLSearchParams(location.hash.slice(1)).get("group");
    if (code) setInvite(code);
    else refresh();
  }, []);
  useEffect(() => {
    if (!me) return;
    const ctrl = new AbortController();
    async function watch() {
      while (!ctrl.signal.aborted) {
        try {
          const r = await api("events", null, { signal: ctrl.signal });
          await readLines(r, (data) => {
            setOrders(data.orders);
            setCart(data.cart);
          });
        } catch {
          if (!localStorage.getItem("twiggy-token")) {
            notify("Session expired. Please log in again.");
            setMe(null);
            break;
          }
        }
        await new Promise((resolve) => setTimeout(resolve, 2000));
      }
    }
    watch();
    return () => ctrl.abort();
  }, [me]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages]);
  async function newChat() {
    if (busy) return;

    // Preserve the basket but withdraw the previous conversation's pending yes.
    try {
      await api("chat/reset", {});
      setMessages([]);
      close();
    } catch (err) {
      notify(err.message);
    }
  }
  function send(text) {
    if (!text.trim() || busy) return;
    open("");
    working(true);
    edit("");
    const row = { question: text, text: "", tools: [] };
    setMessages((old) => [...old, row]);
    function update(delta) {
      setMessages((old) => [...old.slice(0, -1), { ...old.at(-1), ...delta }]);
    }
    (async () => {
      try {
        const response = await api("chat", { text });
        let words = "",
          trace = [];
        await readLines(response, (event) => {
          if (event.event === "tool") {
            trace = [...trace, event];
            update({ tools: trace });
          } else if (event.event === "delta") {
            words += event.text;
            update({ text: words });
          } else update(event);
        });
        setCart(await api("cart"));
        setOrders(await api("orders"));
      } catch (err) {
        update({ text: err.message });
      } finally {
        working(false);
      }
    })();
  }
  async function change(d, qty) {
    try {
      setCart(
        await api("cart", {
          dish_id: d.id,
          quantity: qty ?? 1,
          mode: qty == null ? "add" : "set",
        }),
      );
      if (qty == null) notify("Added to cart");
    } catch (err) {
      notify(err.message);
    }
  }
  async function clear() {
    try {
      setCart(await api("cart", null, { method: "DELETE" }));
      setMessages([]);
      close();
    } catch (e) {
      notify(e.message);
    }
  }
  async function cancel(o) {
    try {
      await api("orders/" + o.order_id + "/cancel", {});
      setOrders(await api("orders"));
      notify("Order cancelled");
    } catch (e) {
      notify(e.message);
    }
  }
  function voice() {
    if (mic) {
      speech.current.stop();
      return;
    }
    const Recognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      notify("Speech input unavailable. Try Chrome or type your request.");
      return;
    }
    const r = new Recognition();
    speech.current = r;
    r.lang = "en-IN";
    r.onresult = (e) => edit(e.results[0][0].transcript);
    r.onerror = () => notify("Couldn’t hear you. Check microphone access.");
    r.onend = () => listening(false);
    r.start();
    listening(true);
  }
  const usual = orders.find((o) => o.status !== "CANCELLED");
  const live = orders.find(
    (o) => !["DELIVERED", "CANCELLED"].includes(o.status),
  );
  const toast = msg && (
    <div className="toast" role="status">
      {msg}
    </div>
  );
  const basket = me && (
    <Cart {...{ cart, change, open, send, busy, clear }} profile={me.profile} />
  );
  if (invite)
    return (
      <main className="guest">
        <Genie size={48} />
        <Browse {...{ invite, notify }} />
        {toast}
      </main>
    );
  if (!me)
    return (
      <div className="loading">
        <Genie />
        <h2>Twiggy Genie</h2>
        <button className="reviewButton" onClick={refresh}>
          Connect to kitchen
        </button>
        {toast}
      </div>
    );
  return (
    <>
      <header>
        <div className="bar">
          <button className="brand" onClick={newChat}>
            <Genie size={36} />
            Twiggy<span>Genie</span>
          </button>
          <button className="location" onClick={() => open("profile")}>
            <MapPin size={17} />
            {me.profile.city}
            <ChevronDown size={15} />
          </button>
          <nav className="ml-auto flex gap-2">
            <button className="current" onClick={close}>
              <MessageCircle size={17} />
              Chat
            </button>
            <button aria-label="Explore" onClick={() => open("browse")}>
              <Compass size={18} />
              <span>Explore</span>
            </button>
            <button aria-label="Orders" onClick={() => open("orders")}>
              <ReceiptText size={18} />
              <span>Orders</span>
              {live && <i />}
            </button>
          </nav>
          <button
            aria-label="Profile"
            className="avatar"
            onClick={() => open("profile")}
          >
            {me.email ? me.email[0].toUpperCase() : <UserRound size={19} />}
          </button>
        </div>
      </header>
      <main className="shell">
        <div className="chat">
          <div className="history">
            {!messages.length ? (
              <Welcome {...{ send, usual, hour }} />
            ) : (
              <section className="thread">
                <button className="new" disabled={busy} onClick={newChat}>
                  <Plus size={15} /> New chat
                </button>
                {messages.map((m, i) => (
                  <Bubble
                    key={i}
                    msg={m}
                    latest={
                      i === messages.length - 1 &&
                      !busy &&
                      cart.total === m.preview?.total &&
                      m.preview.items.every((line) =>
                        cart.items.some(
                          (d) =>
                            d.id === line.id && d.quantity === line.quantity,
                        ),
                      )
                    }
                    send={send}
                    add={(d) => change(d)}
                  />
                ))}
                <div ref={end} />
              </section>
            )}
          </div>
          {live && (
            <div aria-live="polite" className="live">
              <Order order={live} cancel={cancel} />
            </div>
          )}
          <div className="compose">
            <button className="mobileCart" onClick={() => open("cart")}>
              <ShoppingBag size={16} /> Cart · ₹{cart.total}
            </button>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
            >
              <input
                maxLength={600}
                value={input}
                onChange={(e) => edit(e.target.value)}
                aria-label="Ask Genie"
                placeholder={
                  mic ? "Listening…" : "Ask Genie for anything delicious…"
                }
              />
              <button
                type="button"
                aria-label="Voice input"
                className="mic"
                onClick={voice}
              >
                {mic ? <AudioLines color="#ee4f24" /> : <Mic size={21} />}
              </button>
              <button aria-label="Send" className="send" disabled={busy}>
                {busy ? (
                  <LoaderCircle className="animate-spin" size={20} />
                ) : (
                  <ArrowUp size={23} />
                )}
              </button>
            </form>
            <small>
              <ShieldCheck size={14} /> You confirm before any order is placed.
              · Demo orders only
            </small>
          </div>
        </div>
        <div className="rail">{basket}</div>
      </main>
      {modal && (
        <Modal close={close} key={modal}>
          {toast}
          {modal === "profile" && (
            <Profile
              {...{ me, refresh, close, notify }}
              logout={() => {
                localStorage.removeItem("twiggy-token");
                location.reload();
              }}
            />
          )}
          {modal === "cart" && basket}
          {modal === "share" && <Share notify={notify} />}
          {modal === "browse" && (
            <Browse cart={cart} notify={notify} add={(d) => change(d)} />
          )}
          {modal === "orders" && (
            <div className="stack">
              <h2>Recent orders</h2>
              {!orders.length ? (
                <p>No orders yet.</p>
              ) : (
                orders.map((o) => (
                  <Order key={o.order_id} order={o} cancel={cancel} />
                ))
              )}
            </div>
          )}
        </Modal>
      )}
      {toast}
    </>
  );
}
