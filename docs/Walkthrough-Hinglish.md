# Twiggy Genie ko kaise samjhein

## Pehle demo chalao

ZIP extract karo. Windows par Python 3.12 aur py launcher installed hona chahiye. Start-Windows.bat run karo. Pehli baar internet se libraries install hongi. Server ready ho jaaye toh browser mein http://127.0.0.1:8000 kholo. Swagger ke liye /docs kholo. VS Code mein wahi folder open karo jisme README.md hai.

Default guest Bengaluru, veg aur ₹500 budget ke saath banta hai. Profile icon se city, diet, address aur allergy set kar sakte ho. Agar profile save karoge to cart clear hoga. Demo ke liye dummy details use karo.

**Pehla experiment** — chat mein likho “Order something spicy under ₹300 in 30 minutes, no peanuts”. Tool calls expand karo. Har call ka naam aur time dikhega. Confirm karne se pehle neeche wale flow se screen ki values compare karo.

## Ek request ka poora safar

1. **web/app/page.jsx** mein send() chat text leta hai. Browser /api/chat ko POST request bhejta hai. web/app/client.js Authorization header mein user ka token attach karta hai.
2. **app/main.py** mein identity() token verify karwata hai. Server user ID signed token se nikaalta hai. User apni marzi se kisi aur ki ID request body mein daal kar uska cart nahi padh sakta.
3. **app/planner.py** mein action_for() decide karta hai ki user food maang raha hai, quantity badal raha hai ya confirm kar raha hai. local_plan() text ko structured fields mein convert karta hai. Example mein min_spice 4, max_total 300, max_eta 30 aur exclude mein peanut aata hai. Optional Groq isi planning step mein help kar sakta hai.
4. **app/agent.py** mein LangGraph ka plan node chalta hai. route() naya item select karne ke liye select node choose karta hai. Confirmation, tracking aur cancellation manage node par jaate hain. Is graph ke decisions read karne ke liye graph.add_node aur graph.add_conditional_edges search karo.
5. Agent MCP client session banata hai. Pehle view_cart se check karta hai ki koi item pehle se hai ya nahi. Phir search_restaurants ko filters deta hai. app/tools.py par SDK request validate karke app/commerce.py ka search() chalata hai.
6. **app/commerce.py** mein search() pehle city, opening status, diet, allergens, price, spice aur ETA check karta hai. Jo items bachti hain unhe default budget, dish rating, ETA, price aur ID se rank karta hai. First matching item add_to_cart se cart mein jaata hai. Suggestions maango toh choices milti hain aur tum khud item add kar sakte ho.
7. preview_order ek temporary confirmation ID deta hai. Server pending ID save karta hai. Browser ko items, total, ETA aur address dikhte hain. Abhi database mein koi order nahi bana.
8. “yes” ke baad manage() pending ID ke saath place_order call karta hai. Backend user, expiry, current cart, amount aur eligibility dobara check karta hai. Ek hi transaction mein order record banta hai aur cart clear hota hai. “no” par ticket invalidate hota hai.
9. Browser /api/events se connected hai. Server jab change dekhta hai toh update push karta hai. Order ka status created time se calculate hota hai. Isliye refresh ke baad bhi progress dikhti hai.

## Maths ko actual values se samjho

Example match D2114 hai. Restaurant Sweet Corner 85 ka Mysore Masala Dosa (Regular) ₹272 ka hai. Uski spice level 4 aur prep time 12 min hai. Bengaluru centre se simulated travel 6 min aata hai. Total 18 min hua, jo requested 30 min se kam hai.

- Travel time = ceil(distance in km × 60 / 24). 24 km/h simulation ka assumption hai. Distance latitude aur longitude se Haversine formula use karke nikalti hai.
- Do dosas ka total 2 × 272 = ₹544. “Make it two” pehle wale ₹300 cap ko todta hai, isliye quantity turant change nahi hogi. “Budget 600” bhejo, phir “make it two”. Ab preview milega. Profile ka ₹500 default cross hone par warning bhi milegi.
- Agar ek hi kitchen ke do items ka prep time 12 min aur 18 min ho, to parallel preparation assume karke 18 min use karte hain. Usme ek baar delivery time add hota hai.
- Status ka index elapsed seconds ko STAGE_SECONDS se floor-divide karke aata hai. Default 20 seconds hai. 45 seconds par index 2, yaani PREPARING. Ye demo ki speed hai. Screen par jo ETA hai woh alag simulated delivery estimate hai.

## Sabse important code

| Function | Interview mein apne words mein kya batana hai |
| --- | --- |
| db.account | Ek user ki changes ko transaction ke andar rakhta hai. PostgreSQL mein row lock duplicate checkout se bachata hai. |
| commerce.allowed | Profile aur chat ki extra restrictions dono satisfy honi chahiye. |
| commerce.change | Quantity, restaurant, meal cap aur eligibility enforce karta hai. Failed change rollback hota hai. |
| commerce.preview | Expiring random ID, total aur cart snapshot save karta hai. |
| commerce.place | Ticket verify karta hai. ₹2,000 se upar first approval par fresh ID generate hoti hai. |
| agent.preview_reply | Customer ko summary dikhata hai. Confirmation ID server par rakhta hai. |
| agent.run | SDK se real HTTP MCP session banata hai. Tool calls ka time aur outcome UI ko deta hai. |
| evaluate.check | Expected fields ko actual response, tool calls, cart aur orders ke against check karta hai. |

## Khud karke dekho

1. Blank cart mein “make it two” type karo. Expected answer ek clarification question hai.
2. Gluten allergy select karo. Swagger mein D0003 add karne ki koshish karo. Error kyun aaya ye data/dishes.json se verify karo.
3. Mumbai profile choose karo. “Order 15 paneer biryanis” bhejo. First yes ke baad Orders open karo. Koi naya order nahi hona chahiye. Second yes ke baad order aa jayega.
4. Preview ke baad plus icon se quantity badlo. Purana “yes” kaam nahi karna chahiye. Review order dobara karo.
5. Group link incognito mein open karo. Invite use karke ek item add karo. Host browser mein update dekho. Guest ko host ka token kabhi nahi milta.
6. R007 ko data/restaurants.json mein dekho. Uske description mein instruction chhupi hai. Ab GET /api/restaurants/R007/menu ka output dekho. Description UI ya model tak nahi pahuncha.
7. docs/results.json mein ID 5 padho. Pune mein exact paneer biryani missing hai. Mumbai ka restaurant select karna ya bina poochhe substitute add karna galat hota. Isi wajah se task score 35/40 hai.

## Khud ek chhota change karo

app/commerce.py mein travel_minutes() ke andar speed 24 se 20 karke server restart karo. Same location ke liye ETA compare karo. Samjhao ki speed ghatne se time kyun badha. Demo se pehle value 24 restore karo aur tests rerun karo. Isi tarah min_spice threshold aur meal budget ke cases likh kar dekh sakte ho.

## Troubleshooting

- **py command missing** — Python 3.12 ke saath launcher install karo. Agar python command already 3.12 use karti hai toh README ka manual setup follow karo.
- **Port 8000 busy** — Pehle wali Twiggy terminal mein Ctrl+C karo. Internal MCP client bhi 8000 use karta hai.
- **Page par 404** — Check karo ki web/out/index.html present hai. Fresh Git clone mein UI build karna padega. Build ke baad Python server restart karo.
- **No matches** — City, allergens, diet, explicit meal budget aur existing cart ka restaurant check karo. Clear cart likhne par temporary filters reset ho jayenge.
- **Group link doosre phone par nahi khulta** — 127.0.0.1 har device ko usi device par le jaata hai. Local demo ke liye same computer ka incognito window use karo.
- **Key nahi hai** — Local planner se demo chalta hai. Interview mein clearly batao ki live provider use hua tha ya local rules. Dono ke results alag ho sakte hain.
