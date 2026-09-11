"""
app.py
Streamlit chat UI for the order-status bot.
Run: streamlit run app.py
"""

import streamlit as st
from chat_engine import run_chat

st.set_page_config(page_title="Order Status Bot", page_icon="📦")
st.title("📦 Order Status Chatbot")
st.caption("Ask about an order — status, contents, delivery, or a customer's order history.")

if "history" not in st.session_state:
    st.session_state.history = []  # role/content pairs sent to the model
if "display" not in st.session_state:
    st.session_state.display = []  # what's shown on screen

# Replay prior turns
for turn in st.session_state.display:
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])

user_input = st.chat_input("e.g. Where is my order #1002?")

if user_input:
    st.session_state.display.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Checking..."):
            try:
                reply, st.session_state.history = run_chat(
                    user_input, st.session_state.history
                )
            except Exception as e:
                reply = f"Error talking to the model: {e}"
        st.markdown(reply)

    st.session_state.display.append({"role": "assistant", "content": reply})

with st.sidebar:
    st.subheader("Sample orders in DB")
    st.code(
        "1001-1002 -> Ishan Tripathi\n"
        "1003-1004 -> Priya Sharma\n"
        "1005-1006 -> Rahul Verma\n"
        "1007-1008 -> Ananya Gupta\n"
        "1009-1010 -> Karan Mehta",
        language="text",
    )
    st.caption("Try: \"What's in order 1007?\" or \"What orders has Priya placed?\"")
