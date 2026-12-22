"""InsightDock in Oracle SH mode: the normal app plus answers from Oracle's documents.

    ./run_oracle_sh.sh            (sets the Oracle settings for this run only; your .env is not changed)

Every question still goes through the unchanged InsightDock app (chat_app.py). Before it runs, this wrapper asks
the configured model whether the queued question is about the sales DATA or about Oracle's DOCUMENTS
(SH schema README, FY2026 Form 10-K). Document questions are answered here with chunk-id sources;
everything else (data questions, dashboards, reports, greetings, attachments) is left to InsightDock,
whose SQL prompt gets a few Oracle SH notes and example question -> SQL pairs (oracle_docs.SQL_HINTS).
"""
import streamlit as st

import chat_app
from chatbot import oracle_docs
from chatbot.config import Settings
from chatbot.dashboard import is_dashboard_request
from chatbot.llm import ChatModel, ModelError
from chatbot.reports import is_report_request


def answer_document_question() -> None:
    """If the queued question is a document question, answer it and remove it from the queue."""
    prompt = st.session_state.get("queued_chat_prompt")
    messages = st.session_state.get("messages") or []
    if (not prompt or not oracle_docs.enabled() or not messages or messages[-1].get("role") != "user"
            or messages[-1].get("attachments") or is_dashboard_request(prompt) or is_report_request(prompt)):
        return
    try:
        settings = Settings.from_env()
        if not settings.openai_consent or not settings.api_key:
            return                                   # InsightDock shows its own setup notice
        model = ChatModel(settings)
        if oracle_docs.route(model, prompt) != "docs":
            return                                   # data question: InsightDock writes and runs the SQL
        text = oracle_docs.as_markdown(oracle_docs.answer(model, prompt))
    except (ModelError, OSError, ValueError) as exc:
        text = f"I couldn't search the Oracle documents just now ({exc}). Nothing was executed."
    st.session_state.pop("queued_chat_prompt", None)
    st.session_state.messages.append({"role": "assistant", "text": text})
    st.session_state.messages = st.session_state.messages[-20:]
    chat_app.save_chat()


chat_app.ChatModel = oracle_docs.OracleChatModel   # Oracle mode only: data questions get the SH notes
answer_document_question()
chat_app.main()
