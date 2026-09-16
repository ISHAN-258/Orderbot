"""
chat_engine.py
LLM + function-calling loop, with a daily token budget so no one
(accidentally or on purpose) burns through the Groq free quota.

Backend picked by LLM_BACKEND env var: "groq" (default) | "openai" | "azure".
"""

import os
import json
import time
from dotenv import load_dotenv
from db_functions import TOOLS, FUNCTION_MAP

load_dotenv()

BACKEND = os.getenv("LLM_BACKEND", "groq").lower()

if BACKEND == "azure":
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    )
    MODEL_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT")

elif BACKEND == "groq":
    from openai import OpenAI

    client = OpenAI(
        api_key=os.getenv("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
    )
    MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

else:  # "openai"
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    MODEL_NAME = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

SYSTEM_PROMPT = (
    "You are a helpful customer support assistant for an online store. "
    "Answer questions about orders using the tools available to you. "
    "Always call a tool to look up real data before answering — never guess "
    "order details. If a lookup fails, tell the customer clearly. "
    "Keep answers short and friendly."
)

# ---- Token budget guard ----
# Resets every 24h. Prevents the free Groq quota (or a paid key) from
# being drained by accidental loops, long messages, or misuse.
DAILY_TOKEN_LIMIT = int(os.getenv("DAILY_TOKEN_LIMIT", "50000"))
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "500"))
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "6"))  # user+assistant pairs kept

_usage = {"tokens_used": 0, "window_start": time.time()}


def _check_and_reset_window():
    if time.time() - _usage["window_start"] > 86400:  # 24 hours
        _usage["tokens_used"] = 0
        _usage["window_start"] = time.time()


def get_remaining_budget() -> int:
    _check_and_reset_window()
    return max(0, DAILY_TOKEN_LIMIT - _usage["tokens_used"])


class TokenLimitExceeded(Exception):
    pass


def run_chat(user_message: str, history: list[dict] | None = None) -> tuple[str, list[dict]]:
    """
    Run one turn of the conversation.
    Raises TokenLimitExceeded if the daily budget is already used up.
    Raises ValueError if the message is too long.
    """
    if history is None:
        history = []

    _check_and_reset_window()
    if _usage["tokens_used"] >= DAILY_TOKEN_LIMIT:
        raise TokenLimitExceeded(
            f"Daily token budget ({DAILY_TOKEN_LIMIT}) reached. Try again later."
        )

    if len(user_message) > MAX_MESSAGE_CHARS:
        raise ValueError(
            f"Message too long ({len(user_message)} chars). "
            f"Keep it under {MAX_MESSAGE_CHARS} characters."
        )

    # Trim history so old turns don't silently balloon token usage
    trimmed_history = history[-(MAX_HISTORY_TURNS * 2):]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + trimmed_history + [
        {"role": "user", "content": user_message}
    ]

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
    )
    _record_usage(response)

    msg = response.choices[0].message

    while msg.tool_calls:
        messages.append(msg)

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            fn_args = json.loads(tool_call.function.arguments)
            fn = FUNCTION_MAP.get(fn_name)
            result = fn(**fn_args) if fn else {"error": f"Unknown function {fn_name}"}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result),
                }
            )

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        _record_usage(response)
        msg = response.choices[0].message

    final_text = msg.content or ""
    updated_history = trimmed_history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": final_text},
    ]
    return final_text, updated_history


def _record_usage(response):
    usage = getattr(response, "usage", None)
    if usage and getattr(usage, "total_tokens", None):
        _usage["tokens_used"] += usage.total_tokens
