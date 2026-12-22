# Ordo — AI order-support agent

A customer-support chatbot for a demo online store. Ask
"Where is my order 1009?", "What's in 1004?", "Track 1003", "Show my orders"
or "Cancel order 1002" — the LLM picks the right database lookup itself
(function / tool calling), the backend runs it, and the bot replies in plain
words. English, Hindi and Hinglish all work.

**Runs completely free:** Groq's free AI tier + Vercel's free plan, and the
demo data loads into SQLite on its own — no paid database, no cloud credits.

## What it can do

| Tool the LLM can call | What it does | Guardrail |
|---|---|---|
| `get_order_status` | status, courier, ETA, latest update | — |
| `get_order_items` | products, quantities, prices, total | — |
| `track_shipment` | full tracking timeline | — |
| `get_customer_orders` | a customer's order list | needs the customer's **email**, not just a name |
| `request_cancellation` | cancels an order that hasn't shipped | email must match the order; only Processing / Packed |

The UI shows which lookups the model chose for every answer (e.g.
"⚙ Checked status #1009"), so visitors can see the agent working.

## Architecture

```
React + TypeScript UI ──/api/chat──▶ FastAPI ──▶ Groq (gpt-oss) or xAI Grok
                                       │              │ picks a tool + arguments
                                       ▼              ▼
                              db_functions.py ◀── tool call
                                       │  fixed, parameterised SQL
                                       ▼
                     SQLite in memory (from data/*.csv)  — or any Postgres via DATABASE_URL
```

- The LLM never sees the database or writes SQL — it only chooses from 5 tools.
- Keys stay on the server; the browser only talks to `/api`.
- Guardrails: daily token budget, message length cap, last 6 turns of history,
  at most 4 tool rounds per message, the browser can't send `system`/`tool`
  messages, emails are masked in the tool trace.
- If a model is retired or busy, the next backup model is tried automatically.

## Demo data

`backend/data/` has 18 fake customers, 56 orders, 115 line items and 188
tracking events (`customers.csv`, `orders.csv`, `order_items.csv`,
`tracking_events.csv`). Replace the CSVs to use other data — no code change.
"Reset demo" in the UI undoes cancellations.

Try: `ishan@example.com` (orders 1001–1004), `priya@example.com` (1005–1006),
`rahul@example.com` (1007–1010).

## Deploy on Vercel (free)

1. vercel.com → **Add New → Project** → import this repo. Leave the settings as
   they are (`vercel.json` builds the frontend and the Python API together).
2. **Settings → Environment Variables**: add `GROQ_API_KEY`
   (free at console.groq.com/keys). Optional: `XAI_API_KEY` for Grok.
3. **Deploy**, then open `/api/health` — it should say `"ai": ["groq"]`.

## Run locally

```bash
# backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # paste GROQ_API_KEY
uvicorn main:app --reload --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173 (proxies /api to :8000)
```

Tests (no network, no key — the LLM is faked):

```bash
cd backend && pip install pytest httpx && python -m pytest -q
```

## Using a real Postgres (optional)

Create a free database on Neon or Supabase, put its connection string in
`DATABASE_URL`, `pip install psycopg2-binary`, and run
`python load_csv_to_db.py` once. Everything else stays the same.

## Files

```
api/index.py              Vercel entry → backend FastAPI app
backend/main.py           /api/chat, /api/health, /api/reset
backend/chat_engine.py    LLM loop, providers + fallbacks, token budget, system prompt
backend/db_functions.py   the 5 tools + their schemas
backend/db.py             SQLite (default) / Postgres layer, CSV loader
backend/data/*.csv        demo data
frontend/src/App.tsx      chat UI with tool trace
```
