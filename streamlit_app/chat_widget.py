from typing import Iterator

import streamlit as st
from pymongo.errors import PyMongoError

from streamlit_app.agent import stream_answer
from streamlit_app.config import AVATARS, CHAT_HEIGHT, SUGGESTIONS, WELCOME


def _render(role: str, content: str) -> None:
    with st.chat_message(role, avatar=AVATARS[role]):
        st.markdown(content)


def _answer_question(question: str) -> str:
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        try:
            with st.spinner("Looking through the applicants..."):
                stream = stream_answer(question)
                first = next(stream, "")   # waits through tool calls

            def _chain() -> Iterator[str]:
                if first:
                    yield first
                yield from stream

            return st.write_stream(_chain())
        except PyMongoError as error:
            answer = (
                "Sorry, I couldn't reach the applicant database just now. "
                f"({error})"
            )
            st.error(answer)
            return answer
        except Exception as error:
            answer = (
                "Sorry, I couldn't get a response from the language model. "
                f"Is Ollama running and is the model tool-calling capable? ({error})"
            )
            st.error(answer)
            return answer


def render_chat_widget() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("chat_open", True)

    if not st.session_state.chat_open:
        # Collapsed: only the floating button
        with st.container(key="chat_launcher"):
            if st.button("Ask your data", icon=":material/chat:", key="open_chat"):
                st.session_state.chat_open = True
                st.rerun()
        return

    with st.container(key="chat_widget"):

        # ----- header -----
        with st.container(key="chat_header"):
            title_col, new_col, hide_col = st.columns([5, 2, 2], vertical_alignment="center")
            title_col.markdown(
                '<div class="chat-title">Recruiting Assistant</div>'
                '<div class="chat-sub">Online</div>',
                unsafe_allow_html=True,
            )
            if new_col.button("New", icon=":material/add:", key="new_chat", help="Start a new conversation"):
                st.session_state.messages = []
                st.rerun()
            if hide_col.button("Hide", icon=":material/close:", key="hide_chat", help="Minimize chat"):
                st.session_state.chat_open = False
                st.rerun()

        # Layout order: message area first, input below it.
        messages_box = st.container(height=CHAT_HEIGHT, border=False)
        typed = st.chat_input("Type your question...")

        # ----- messages -----
        with messages_box:
            _render("assistant", WELCOME)
            for message in st.session_state.messages:
                _render(message["role"], message["content"])

            picked = None
            suggestion_slot = st.empty()
            if not st.session_state.messages:
                with suggestion_slot.container():
                    for suggestion in SUGGESTIONS:
                        if st.button(
                            suggestion,
                            key=f"suggest_{suggestion}",
                            use_container_width=True,
                        ):
                            picked = suggestion

            question = picked or typed
            if question:
                suggestion_slot.empty()
                st.session_state.messages.append({"role": "user", "content": question})
                _render("user", question)

                answer = _answer_question(question)
                st.session_state.messages.append({"role": "assistant", "content": answer})