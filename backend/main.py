"""
main.py
FastAPI backend. The React (.tsx) frontend calls this over HTTP —
keeps the Groq key and Postgres credentials on the server, never
exposed to the browser.

Run:
    uvicorn main:app --reload --port 8000
"""

import logging
import os
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from chat_engine import run_chat, TokenLimitExceeded, NoProvider, get_remaining_budget, PROVIDERS
from db import reset_demo_data
from guard import add_guard

log = logging.getLogger("orderbot")

app = FastAPI(title="Order Status Bot API")

# On Vercel the page and the API share one domain, so CORS is only needed
# for local dev or a frontend hosted elsewhere (ALLOWED_ORIGINS, comma-separated).
origins = ["http://localhost:5173", "http://127.0.0.1:5173"] + [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Every chat message uses the free AI quota
add_guard(app, {"/api/chat": 12, "/api/reset": 4}, everything=120)


class ChatMessage(BaseModel):
    # Only user/assistant turns may come from the browser. A "system" or
    # "tool" message here could rewrite the bot's rules or fake DB results.
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)


class ToolCall(BaseModel):
    name: str
    args: dict
    ok: bool


class ChatResponse(BaseModel):
    reply: str
    history: list[ChatMessage]
    tokens_remaining: int
    tools_used: list[ToolCall] = []


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "ai": [p["name"] for p in PROVIDERS] or "no key set",
        "database": "postgres" if os.getenv("DATABASE_URL") else "sqlite (demo data)",
        "tokens_remaining": get_remaining_budget(),
    }


@app.post("/api/reset")
def reset():
    """Undo demo cancellations (SQLite mode only)."""
    if os.getenv("DATABASE_URL"):
        raise HTTPException(status_code=400, detail="Reset only works with the built-in demo data.")
    reset_demo_data()
    return {"status": "reset"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    try:
        reply, updated_history, tools_used = run_chat(req.message, history)
    except NoProvider as e:
        raise HTTPException(status_code=503, detail=str(e))
    except TokenLimitExceeded as e:
        raise HTTPException(status_code=429, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        # Log the details on the server; don't show internals to the user
        log.exception("Chat request failed")
        raise HTTPException(status_code=500, detail="The bot could not answer this one. Send it again in a minute.")

    return ChatResponse(
        reply=reply,
        history=updated_history,
        tokens_remaining=get_remaining_budget(),
        tools_used=tools_used,
    )
