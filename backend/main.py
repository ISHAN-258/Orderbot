"""
main.py
FastAPI backend. The React (.tsx) frontend calls this over HTTP —
keeps the Groq key and Postgres credentials on the server, never
exposed to the browser.

Run:
    uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from chat_engine import run_chat, TokenLimitExceeded, get_remaining_budget

app = FastAPI(title="Order Status Bot API")

# Allow the local React dev server to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []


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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error talking to the model: {e}")

    return ChatResponse(
        reply=reply,
        history=updated_history,
        tokens_remaining=get_remaining_budget(),
    )
