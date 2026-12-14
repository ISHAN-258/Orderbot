"""
main.py
FastAPI backend. The React (.tsx) frontend calls this over HTTP —
keeps the Groq key and Postgres credentials on the server, never
exposed to the browser.

Run:
    uvicorn main:app --reload --port 8000
"""

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from chat_engine import run_chat, TokenLimitExceeded, get_remaining_budget

log = logging.getLogger("orderbot")

app = FastAPI(title="Order Status Bot API")

# Allow the local React dev server to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    # Only user/assistant turns may come from the browser. A "system" or
    # "tool" message here could rewrite the bot's rules or fake DB results.
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)


class ChatResponse(BaseModel):
    reply: str
    history: list[ChatMessage]
    tokens_remaining: int


@app.get("/api/health")
def health():
    return {"status": "ok", "tokens_remaining": get_remaining_budget()}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    try:
        reply, updated_history = run_chat(req.message, history)
    except TokenLimitExceeded as e:
        raise HTTPException(status_code=429, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        # Log the details on the server; don't show internals to the user
        log.exception("Chat request failed")
        raise HTTPException(status_code=500, detail="Something went wrong. Please try again.")

    return ChatResponse(
        reply=reply,
        history=updated_history,
        tokens_remaining=get_remaining_budget(),
    )
