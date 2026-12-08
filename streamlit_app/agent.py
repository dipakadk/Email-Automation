from datetime import date
from typing import Iterator

import streamlit as st
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage

from src.core.config.settings import settings
from streamlit_app.config import HISTORY_TURNS
from streamlit_app.prompts import SYSTEM_PROMPT
from streamlit_app.tools import TOOLS


@st.cache_resource(show_spinner=False)
def get_agent():
    return create_agent(
        model=settings.llm,          # chat model must support tool calling
        tools=TOOLS,
        system_prompt=f"{SYSTEM_PROMPT}\nToday's date is {date.today().isoformat()}.",
    )


def _history_messages() -> list:
    # Everything except the question currently being answered.
    past = st.session_state.messages[:-1][-HISTORY_TURNS:]
    return [
        HumanMessage(content=m["content"]) if m["role"] == "user"
        else AIMessage(content=m["content"])
        for m in past
    ]


def _text_from_chunk(chunk: AIMessageChunk) -> Iterator[str]:
    if isinstance(chunk.content, str):
        if chunk.content:
            yield chunk.content
    elif isinstance(chunk.content, list):
        for block in chunk.content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                yield block["text"]


def stream_answer(question: str) -> Iterator[str]:
    agent = get_agent()
    messages = [*_history_messages(), HumanMessage(content=question)]

    # stream_mode="messages" yields (message_chunk, metadata) as tokens are generated.
    for chunk, _meta in agent.stream({"messages": messages}, stream_mode="messages"):
        # Only forward model text; skip tool results and tool-call fragments.
        if isinstance(chunk, AIMessageChunk) and not chunk.tool_call_chunks:
            yield from _text_from_chunk(chunk)