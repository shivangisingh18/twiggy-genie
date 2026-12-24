# Interview practice and submission checklist

## 30-second explanation

“Twiggy is a simulated food ordering service with eight authenticated MCP tools. I use LangGraph to route a user turn into meal selection or cart and order management. The same commerce functions enforce dietary limits, ownership and expiring confirmations for the web app and MCP clients. A local parser supports offline demos, and an optional Groq call can propose structured filters. I measured the default path on all 40 supplied requests.”

Practise the explanation in your own words. Only claim runs you personally reproduced. If asked about AI assistance, describe what was generated, what you reviewed, which failures you reproduced and what you changed.

## Technical questions

**1. Why use MCP when REST already works?**  
REST serves the web UI and ordinary clients. MCP provides discoverable typed tools that another assistant can list and invoke. Both reuse one commerce service, so the ingredient and checkout rules stay consistent.

**2. What did LangGraph add?**  
It separates planning from two execution paths. A yes goes to order management. A food request goes to selection. The graph can be tested without paying for model inference. The order of actions is controlled by Python.

**3. Is this a fully model-driven agent?**  
The measured run used deterministic extraction. The optional Groq function call proposes a Plan. The model does not get the token, raw restaurant descriptions or permission to approve a checkout. The trade-off is less flexibility with unusual phrases. The local run does not establish Groq accuracy.

**4. Why do you need both a bearer token and a confirmation ID?**  
The token identifies the caller. A confirmation ID refers to one reviewed cart for a limited time. Someone can be logged in while holding an outdated preview. A cart edit, expiry or checkout invalidates that preview.

**5. What happens if two place_order calls arrive together?**  
Postgres locks the account row. The first transaction accepts and consumes the ticket. The next reads the new state and fails. Test confirmation_and_isolation checks for one success and one conflict. This prevents duplicate placement. It does not return a previous result on retry the way a full idempotency-key API could.

**6. What about an order above ₹2,000?**  
The first call returns CONFIRM_AGAIN and a different ID. There is no order record yet. The new ID is required after a second yes. A third-party MCP client must collect both approvals in its UI.

**7. How do you handle prompt injection?**  
Restaurant descriptions are free text and unnecessary for search. They are excluded from the catalogue projection before results reach tools. Inspect R007 to demonstrate this. A future feature that summarizes reviews would need another trust boundary and tests for hostile content.

**8. Why separate default budget and explicit budget?**  
The profile is a reusable preference. A customer can order a group meal costing more than their usual budget. An explicit meal limit is enforced for the current cart. A high-value checkout always requires two approvals.

**9. How do group orders work?**  
A random expiring invite, stored in a URL fragment and passed in a dedicated header, authorizes viewing and adding to one basket. Guests cannot remove dishes or submit the host's order. Additions invalidate the preview. Invitees must assess their own food restrictions because only the host profile is applied.

**10. How does the simulation continue if the browser closes?**  
The server calculates status using the order timestamp whenever it is read. The browser receives SSE changes while open. An actual delivery integration would replace this with courier events and durable status updates.

**11. What is the difference between streaming replies and SSE here?**  
Chat uses a POST followed by newline-delimited JSON events for tool calls, incremental answer text and final data. Order updates use a longer-lived event stream. Text is composed by the app and streamed in pieces. This implementation does not stream model tokens directly.

**12. Why did five cases fail?**  
The requested city did not have the exact dish or cuisine under the specified constraints. We kept these cases in the denominator. The app offered to search again. In an interview, open docs/results.json and explain one example instead of quoting a success rate without context.

**13. What do the zero violations and zero dollar cost mean?**  
The checker found none of the conditions it measures in that run. This is limited evidence. The parser used no paid model calls, so model API spend was zero. Compute, hosting and engineering time are outside this metric.

**14. How would you scale it?**  
Move city and eligibility filters into indexed database queries, use pagination and geospatial indexes for larger menus, use separate cart and cart-item tables, move event distribution to a shared broker, add rate limits and protect the evaluation endpoint. Measure p95 latency under concurrent sessions.

**15. How would you test the model-assisted version?**  
Keep the same inputs, use isolated accounts, pin the model ID, record tokens, cost, latency and fallbacks, then repeat several times. Add unseen paraphrases and multi-turn tasks. Compare failed examples before deciding if the added cost is justified.

## Demo and submission

- Run a fresh installation and rehearse one successful order, one blocked cart edit, one ambiguous request and a two-step confirmation. Use a separate profile to avoid mixing scenarios.
- Confirm that health reports 120 restaurants and 3,000 dishes. Use Inspector to list tools and test a known ID. Keep authentication values out of screenshots.
- Rerun the evaluation and read each failure. If you change the implementation, update README with actual new measurements and label the planner mode.
- Create the required **public GitHub repository after the brief unlock** under the applicant's own account. Use an empty repo and verify the destination before pushing. Do not commit .env, .local-key, a database, account tokens, virtual environments or dependency directories. Check the round's dataset redistribution terms before publishing the seed files. If distribution is restricted, use the supplied download and document local extraction into data/.
- If a hosted URL is required, set the correct HTTPS origin, protect credentials, test access from a separate client and verify that the proxy allows streaming. Localhost is only for your own machine.
- Keep the project explanation honest. Mention the simulator, data limits, AI-tool use and tests you personally ran. Confirm the submission deadline and timezone on the internship portal.
