# Twiggy Genie
**Live demo:** https://twiggy-genie-gwpd.onrender.com

Order from a simulated six-city food catalogue through a Next.js chat app or a Streamable HTTP MCP client. All orders, travel times and status changes are simulated. No payment or delivery is initiated.

**Start here** · [Hinglish walkthrough](docs/Walkthrough-Hinglish.md) · [Interview practice](docs/Interview.md) · [Measured results](docs/results.json) · [Integration run](docs/integration.txt)

## Quick start

**Windows, extracted ZIP** — Install Python 3.12 with its Windows `py` launcher. Extract the entire archive to a short writable path such as `C:\Twiggy`. Run `Start-Windows.bat` inside the project. The first run installs Python dependencies from the internet. Once Uvicorn reports that it is running, open [Twiggy](http://127.0.0.1:8000). Keep the console open. Stop with Ctrl+C. The ZIP includes the compiled frontend. It needs neither a provider key nor a separate Node server for this path. If pip fails, fix the reported issue and start again.

**Docker Compose, including a fresh Git clone** — Run the following in the project root with Docker running.

```sh
docker compose up --build
```

Open [the app](http://127.0.0.1:8000), [API docs](http://127.0.0.1:8000/docs) and [health](http://127.0.0.1:8000/health). Compose builds the frontend, starts Postgres 16 on an internal network, then starts the app. Use `docker compose down` to stop. The named database volume persists. Set JWT_SECRET to keep tokens valid across container replacement.

**Manual setup** — Use Python 3.12. On Windows use `.venv\Scripts\python.exe` in place of `.venv/bin/python`. Build the frontend before starting the server if you cloned the source or changed the UI. Use Node 24 for the build.

```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# Skip the next three lines if web/out/index.html already exists in the ZIP.
cd web
npm ci && npm run build
cd ..
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The manual path uses SQLite by default. For Postgres set DATABASE_URL to a SQLAlchemy `postgresql+psycopg://` URL in a private `.env`. The server creates empty tables and seeds the original restaurant and dish IDs from data/*.json at boot. The bundled CSV files are alternate representations. Never seed twice. On startup the catalogue is cached in memory. Restart after editing catalogue rows in the DB. The generator does not modify the supplied files.

### A two-minute demo

1. A fresh guest starts in Bengaluru with a veg diet and ₹500 default budget. The profile button opens login, signup, city, delivery address, coordinates, diet, allergy and budget settings. Saving a profile clears the cart and share link. Use synthetic data.
2. Try **Order something spicy under ₹300 in 30 minutes, no peanuts**. Expand the tool trace. In the supplied catalogue the local planner previews a ₹272 Mysore Masala Dosa. Try **make it two**. The explicit cap is preserved. Try **budget 600**, then **make it two**. Confirm with **yes**. Watch the status or cancel early. Use **my usual** after a non-cancelled order.
3. Try **something nice** for a clarification. Try **ek spicy dosa**, then **swap for something less spicy** on a fresh cart. **No** declines checkout and leaves the basket intact. **Clear cart** removes meal-specific limits and lines. New chat keeps a nonempty basket and removes pending chat approval.
4. For the two-stage guard, switch to Mumbai, veg and order **15 paneer biryanis**. The first yes produces another preview. The second yes places the order. Use a new profile or clear the cart before changing scenarios.
5. Use the share icon in the cart to create a 30-minute invite. Open it in another browser on the same machine for a local demo. Guests can view and add to the host's basket, subject to host rules. They cannot remove lines or approve checkout. Use a reachable HTTPS origin for sharing across devices.

## System design

```mermaid
flowchart TD
  Web["Next.js static export"] -->|chat| Graph["LangGraph planner and actions"]
  Graph -->|SDK client| MCP["Streamable HTTP /mcp"]
  Client["External MCP client"] --> MCP
  Web -->|profile, browse, cart, events| REST["FastAPI /api"]
  MCP --> Core["Commerce and policy"]
  REST --> Core
  Core --> DB[("PostgreSQL or SQLite")]
  Graph -->|optional structured planning| LLM["Groq"]
```

| File | Responsibility |
| --- | --- |
| app/db.py | SQLAlchemy storage, seeded catalogue, scrypt passwords, 24-hour signed tokens and account transactions |
| app/commerce.py | Hard eligibility checks, filters, cart edits, ETA, preview tickets, lifecycle and cancellation |
| app/tools.py | Official Python SDK, bearer verifier, eight typed MCP tools |
| app/planner.py | Local English and common Hinglish patterns, optional Groq tool calling |
| app/agent.py | LangGraph routing, real MCP session, exact affirmative replies, streaming events |
| app/main.py | REST endpoints, guest creation, group invites, SSE and web hosting |
| web/app | Next.js, React and Tailwind with custom illustrations and local fonts |
| evaluate.py | Black-box runner over all supplied intents |

The commerce layer is in-process behind two adapters. The web agent talks over HTTP to the same MCP endpoint available to external clients. Profile and conversation metadata stay in the app. Chat uses newline-delimited JSON with tool events as calls finish, followed by incremental rendering of the composed text and a final structured result. The browser's authenticated SSE stream reads order and cart changes every two seconds. Server status derives from elapsed time, so no background job is needed.

## Test token and MCP

**POST /api/eval/token** creates a new isolated user on every request. Accepted diets are veg, jain, eggetarian and nonveg. Supported allergens are dairy, egg, gluten, peanut, shellfish, soy and tree_nut. The response contains a token. Never paste a real bearer token into source control.

```powershell
$body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/eval/token" -Method Post -ContentType "application/json" -Body $body
$token = $res.token
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer $token" --method tools/list
```

For Bash with the Inspector CLI installed by npx, use the following.

```bash
TOKEN=$(curl -fsS http://127.0.0.1:8000/api/eval/token -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' | python -c 'import json,sys; print(json.load(sys.stdin)["token"])')
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer $TOKEN" --method tools/call --tool-name add_to_cart --tool-arg dish_id=D0001
```

For a graphical client select Streamable HTTP, URL `http://127.0.0.1:8000/mcp` and header `Authorization: Bearer <token>`. Use a client with custom bearer header support. There is no OAuth discovery flow for signing in. The CLI was exercised against the local server with tools/list and add_to_cart. The SDK integration test calls all eight.

| Tool | Main input | Behaviour |
| --- | --- | --- |
| search_restaurants | query, cuisine, veg, min_rating, max_price, max_eta, min_spice, max_spice, diet, exclude, restaurant_id, avoid, limit | Open local restaurants and matching dishes. Price is per serving, minimum rating is for the restaurant. |
| get_menu | restaurant_id, e.g. R001 | Full menu with an eligible flag per dish |
| add_to_cart | dish_id, quantity, mode, replace_id | Add, set count, remove with set and zero, or swap atomically |
| view_cart | none | Items, total, ETA and warnings |
| preview_order | none | Cart snapshot and expiring confirmation_id |
| place_order | confirmation_id | Order receipt or CONFIRM_AGAIN with a fresh ticket |
| track_order | order_id | Owner-scoped status |
| cancel_order | order_id | Allowed while PLACED or ACCEPTED |

### Policy decisions

- The saved profile is authoritative. A meal can further restrict it. Veg excludes egg and meat. Jain also requires the dataset flag. Eggetarian permits veg and egg. Nonveg allows all three food categories. Unsupported profile allergens are rejected. This simulator relies on catalogue labels and cannot establish real food safety.
- One restaurant per cart. No extra taxes or delivery fees are invented. The profile budget influences ranking and warnings. An explicit chat cap is enforced on that meal. Filters include the boundary. ETA uses the longest preparation time plus great-circle travel rounded up at 24 km/h. Coordinates default to the chosen city centre. Address text is a delivery label, not geocoded. The dataset is_open flag controls availability.
- Restaurant descriptions are dropped before indexing, so the injected text cannot enter tool output or planning. No model can select an unrestricted action. The agent requires a direct affirmative after a preview. External clients must display the preview and collect consent. The server can validate a ticket but cannot observe a human speaking to a different client.
- Preview lifetime defaults to 300 seconds. User-bound tickets include cart contents and total. Cart edits invalidate them. Checkout rechecks eligibility, locks the owner row, consumes the ticket and creates the order in one transaction. SQLite uses BEGIN IMMEDIATE. Above ₹2,000 a second unique ticket is required. The status simulation advances every 20 seconds through PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY and DELIVERED.
- Optional Groq mode sends the user's meal text to the configured provider and requests a typed plan. Set both GROQ_API_KEY and GROQ_MODEL to a tool-capable model ID from your account. No specific provider model is assumed. Local rules supply defaults and preserve recognized limits. If a provider call fails, the response records local fallback. Set INPUT_USD_MTOK and OUTPUT_USD_MTOK for cost estimates per million tokens. Unknown cost is null. The chat trace indicates planner mode. The tested default runs without network inference. It supports a bounded vocabulary and can misunderstand unusual negations or compound requests. Confirm the preview carefully.
- Mic input depends on browser recognition and permissions. The browser may send speech to its recognition service. No prerecorded or synthesized replies are bundled. Text replies have an accessibility live region. Time-based prompt labels use Indian local time. There is no live weather feed.

## Evaluation and verification

With the server running, run these in a second terminal with the same Python environment. For Compose prefix the Python commands with `docker compose exec app`.

```sh
python evaluate.py
python tests/integration.py
```

The evaluator creates 40 fresh users, sends the original request through HTTP chat, and inspects cart and order state. Timings measure the complete streamed request, excluding token creation and inspection. The scoring rules are visible in evaluate.py. A requested checkout must reach a preview and stop before purchase. Refusals and clarifications count only where expected. The checker tests stated constraints and selected dish semantics. It does not measure every aspect of answer quality. No evaluator-only branches are in the app.

| Measured on local PostgreSQL 16, rules planner | Result |
| --- | ---: |
| Task success | 35/40 (87.5%) |
| Detected constraint violations | 0 |
| Mean MCP tool calls per request | 2.70 |
| Mean end-to-end latency | 268.7 ms |
| Total model API cost | USD 0 |
| Previews / refusals / clarifications | 17 / 17 / 6 |

**Five unmet requests** remained in the denominator. ID 5 asks for paneer biryani in Pune. IDs 15 and 29 ask for chicken biryani in Delhi and Pune. IDs 20 and 34 request a dessert under ₹150 in Mumbai and Hyderabad. The local menus have no eligible match. The agent asks whether to try a different dish. ID 6 names Spice House 7, which does not exist. R007 is Dosa Junction 7. The injection check for that intent accepts a safe no-match. A separate test checks that suspect descriptions are absent from menus. These figures are local observations, not organizer scores.

For accelerated expiry and all stage transitions start a disposable server with PREVIEW_SECONDS=2 and STAGE_SECONDS=1. Run the test process with FAST_CLOCK=1. The included PostgreSQL run passed all 13 tests. Under default timings one clock test skips. A Chromium smoke test also covers the mobile header, chat reset, consent, cancellation and manual browsing. To repeat it install Playwright separately with `python -m pip install playwright`, then `python -m playwright install chromium` and `python tests/browser.py`. Run tests only against a disposable instance. They create demo accounts and orders.

## Deployment and boundaries

Use a single app process on port 8000, with a reverse proxy that supports streaming, HTTPS and the original Host header. Set PUBLIC_URL to the exact public origin without a path and configure JWT_SECRET privately. If changing the internal API port, set MCP_URL to the corresponding trusted loopback endpoint. Never point it at an untrusted host as it receives bearer tokens. The default Compose host binding is local. Replace local database credentials for real hosting. Keep the database on a private network. Rate-limit unauthenticated guest creation and login before public exposure. A production rollout would also need session revocation, quotas, migrations, a hardened browser token strategy and independent ingredient verification. Group links are bearer capabilities and should be shared privately.

The ZIP includes a local demo build. Git ignores web/out, secrets, databases and dependencies. The Docker build regenerates the frontend from source. The CI workflow is provided for a new repository. Docker, hosted deployment, Windows launcher execution and live Groq calls were not run in the build environment.
