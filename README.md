# Order Status Chatbot

Chatbot that answers customer questions about orders by querying a database
autonomously via LLM function/tool calling — no human in the loop.

Handles:
- "Where is my order #1042?"
- "What's in order #1042?"
- "Has order #1042 been delivered yet?"
- "What orders has customer [name] placed?"

## Architecture

```
React (TypeScript) UI  --HTTP-->  FastAPI backend  --tool call-->  Groq LLM
        (frontend/)                  (backend/)                        |
                                         |                              |
                                         v                              v
                                  db_functions.py  <---------  tool_call (name+args)
                                         |
                                         v
                              Azure PostgreSQL (customers, orders)
                                         ^
                                         |
                              load_csv_to_db.py  <--  customers.csv / orders.csv
                               (data ingestion pipeline)
```

The LLM never touches the database directly. It sees three tool
signatures (`get_order_status`, `get_order_items`, `get_customer_orders`)
and picks the one that fits the question — the backend runs the real
SQL and returns the result, which the LLM turns into a natural-language
reply. The React frontend never talks to Groq or Postgres directly —
it only calls the FastAPI backend, so no credentials are ever exposed
to the browser.

## Data pipeline

Sample data lives in `backend/data/customers.csv` and `orders.csv`
rather than being hardcoded in Python. `load_csv_to_db.py` reads those
files and loads them into the Postgres tables — swap in a real data
export later by replacing the CSVs, no code change needed.

## Token / usage guardrails

`chat_engine.py` tracks total tokens used against a rolling 24-hour
window (`DAILY_TOKEN_LIMIT`, default 50,000). Once the budget is used
up, the API returns a 429 error until the window resets. Individual
messages are also capped in length (`MAX_MESSAGE_CHARS`) and only the
last few conversation turns are sent to the model (`MAX_HISTORY_TURNS`)
to keep token use predictable — this protects the free Groq quota from
being drained by long-running or misused sessions.

## Setup & run locally

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# edit .env: paste your Groq API key + Azure Postgres credentials

python load_csv_to_db.py        # loads CSV data into Postgres

uvicorn main:app --reload --port 8000
```

Backend runs at `http://localhost:8000`. Check `http://localhost:8000/api/health`.

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Opens at `http://localhost:5173`.

## Plugging in Azure OpenAI (instead of Groq)

In `backend/.env`, set:

```
LLM_BACKEND=azure
AZURE_OPENAI_API_KEY=<from Azure Portal -> your resource -> Keys and Endpoint>
AZURE_OPENAI_ENDPOINT=<same page>
AZURE_OPENAI_DEPLOYMENT=<the name you gave your model deployment>
```

No code changes needed — `chat_engine.py` switches client automatically
based on `LLM_BACKEND`.

## Push to GitHub

```bash
git init
git add .
git commit -m "React frontend + Azure Postgres + CSV pipeline + token limits"
git branch -M main
git remote add origin <your-repo-url>
git push -u origin main
```

`.env` files and `node_modules/` are gitignored — never committed.

## How it works (to explain to your manager)

The LLM is given a list of "tools" (Python function names, descriptions,
and expected arguments) alongside the user's question — it doesn't see
the database at all. When it decides a question needs real data, it
returns a structured request like `get_order_status(order_id=1042)`.
The backend catches that, runs the SQL query against Postgres, and
sends the result back to the model as JSON. The model then writes the
final natural-language reply using that real data — the LLM's job is
routing and phrasing, not storing or inventing facts.

Source data for the database comes from CSV files, loaded via a small
ingestion pipeline (`load_csv_to_db.py`) rather than being typed
directly into the application code — closer to how a real system would
receive data from another source.
