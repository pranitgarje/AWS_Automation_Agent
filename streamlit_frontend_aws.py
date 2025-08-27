# streamlit_frontend_aws.py

import uuid
import sqlite3
from contextlib import closing

import streamlit as st
from langchain_core.messages import HumanMessage, ToolMessage

from langgraph_backend_aws import chatbot

DB_FILE = "chatbot_aws.db"

# ---------- Helpers ----------
def get_new_thread_id() -> str:
    return str(uuid.uuid4())

def retrieve_all_threads():
    """Return list of thread_ids found in LangGraph checkpoints."""
    all_threads = set()
    try:
        with closing(sqlite3.connect(DB_FILE)) as conn, closing(conn.cursor()) as cur:
            cur.execute("SELECT DISTINCT thread_id FROM checkpoints")
            for (tid,) in cur.fetchall():
                all_threads.add(tid)
    except sqlite3.OperationalError:
        # table may not exist yet
        return []
    return list(all_threads)

# ---------- App ----------
st.set_page_config(page_title="AWS Agent", layout="wide")
st.title("AWS Operations Agent")

# Session init
if "thread_id" not in st.session_state:
    st.session_state.thread_id = get_new_thread_id()

if "chat_threads" not in st.session_state:
    st.session_state.chat_threads = retrieve_all_threads()
    if st.session_state.thread_id not in st.session_state.chat_threads:
        st.session_state.chat_threads.append(st.session_state.thread_id)

# Sidebar: creds + threads
st.sidebar.title("AWS Agent 🤖")
st.sidebar.markdown("Provide your AWS credentials for this chat.")

with st.sidebar.expander("🔑 AWS Credentials", expanded=True):
    aws_access_key = st.text_input("AWS Access Key ID", key="aws_access_key")
    aws_secret_key = st.text_input("AWS Secret Access Key", type="password", key="aws_secret_key")

    if st.button("Save Credentials"):
        if aws_access_key and aws_secret_key:
            config = {"configurable": {"thread_id": st.session_state.thread_id}}
            chatbot.update_state(
                config,
                {
                    "aws_access_key_id": aws_access_key,
                    "aws_secret_access_key": aws_secret_key,
                },
            )
            st.success("Credentials saved to this chat’s state (not shown in chat).")
        else:
            st.warning("Please provide both Access and Secret keys.")

st.sidebar.divider()

if st.sidebar.button("➕ New Chat"):
    st.session_state.thread_id = get_new_thread_id()
    if st.session_state.thread_id not in st.session_state.chat_threads:
        st.session_state.chat_threads.append(st.session_state.thread_id)
    # clear any input boxes
    st.experimental_rerun()

st.sidebar.header("My Conversations")
for thread in reversed(st.session_state.chat_threads):
    label = f"Chat: {thread[:8]}..."
    if st.sidebar.button(label, key=f"thread_{thread}", use_container_width=True):
        st.session_state.thread_id = thread
        st.experimental_rerun()

# Main area
config = {"configurable": {"thread_id": st.session_state.thread_id}}
state = chatbot.get_state(config)
messages = state.values.get("messages", []) if state else []

if not messages:
    st.info("Enter AWS credentials in the sidebar, then try: **list my s3 buckets**")

# Display history (hide ToolMessages)
for msg in messages:
    if isinstance(msg, ToolMessage):
        continue
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        st.markdown(msg.content)

# Input + streaming
if user_input := st.chat_input("What would you like to do on AWS?"):
    st.chat_message("user").markdown(user_input)

    with st.chat_message("assistant"):
        ph = st.empty()
        final_text = ""

        # Stream in 'values' mode so we can inspect the full state each tick
        for chunk in chatbot.stream({"messages": [HumanMessage(content=user_input)]},
                                    config=config,
                                    stream_mode="values"):
            # Find the latest non-Tool assistant message to render
            msgs = chunk.get("messages", [])
            if not msgs:
                continue

            last = msgs[-1]
            if isinstance(last, ToolMessage):
                ph.markdown("⚙️ Working with AWS…")
            else:
                final_text = getattr(last, "content", "")
                ph.markdown(final_text + "▌")

        ph.markdown(final_text)
