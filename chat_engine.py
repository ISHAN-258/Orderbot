"""
chat_engine.py
LLM + function-calling loop. Uses the OpenAI Python SDK, which also works
against Azure OpenAI's endpoint AND Groq's endpoint (both are OpenAI-API
compatible) — so swapping backends later is just changing env vars, no
code rewrite.

Backend picked by LLM_BACKEND env var: "groq" (default, free, no card
needed) | "openai" | "azure".

Flow:
  1. Send user message + tool schema to model.
  2. If model requests a tool call -> run the real Python function -> feed
     result back to model.
  3. Model replies in natural language -> return that to caller.
"""

import os
import json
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
    MODEL_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT")  # deployment name, not model name

elif BACKEND == "groq":
    from openai import OpenAI

    # Groq's API is OpenAI-compatible — same SDK, different base_url.
    # Free API key from console.groq.com, no card required.
    client = OpenAI(
        api_key=os.getenv("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
    )
    MODEL_NAME = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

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


def run_chat(user_message: str, history: list[dict] | None = None) -> tuple[str, list[dict]]:
    """
    Run one turn of the conversation.
    `history` is the prior list of role/content messages (excluding system).
    Returns (assistant_reply_text, updated_history).
    """
    if history is None:
        history = []

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history + [
        {"role": "user", "content": user_message}
    ]

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
    )

    msg = response.choices[0].message

    # Loop while the model keeps requesting tool calls (usually just once)
    while msg.tool_calls:
        messages.append(msg)  # the assistant's tool-call request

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
        msg = response.choices[0].message

    final_text = msg.content or ""
    updated_history = history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": final_text},
    ]
    return final_text, updated_history
