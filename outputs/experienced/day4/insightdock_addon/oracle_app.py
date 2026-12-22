"""InsightDock with the Oracle add-on: your normal app, plus the Oracle SH sales data and Oracle's documents.

    ./run_insightdock.sh      (or: streamlit run oracle_app.py; same .env, same port 8501)

Nothing in chat_app.py changes. For each new question this file decides where the answer should come from
(chatbot/source_router.py), then hands the question to InsightDock as usual:

- app        your own data (the MySQL database and Excel workbook in your .env), exactly as before
- oracle_sh  the Oracle Sales History MySQL database, read-only, with a few Oracle SH notes in the SQL prompt
- docs       Oracle's documents (SH schema README, FY2026 Form 10-K), answered here with chunk-id sources

Name a source to choose it yourself ("in oracle_sh …", "from the employees database …", "in Excel …").
"""
import os
import re
from contextlib import contextmanager
from pathlib import Path

import streamlit as st

# Where the Oracle documents live (set before oracle_docs is imported; a value you export wins).
_BOOTCAMP = Path(os.getenv("ORACLE_BOOTCAMP_DIR", str(Path.home() / "oracle-ai-bootcamp")))
_LOCAL_DOCS = Path(__file__).resolve().parent / "oracle_docs"
if (_BOOTCAMP / "docs").is_dir():                   # your Mac: the bootcamp copy, with its search cache
    os.environ.setdefault("ORACLE_DOCS_DIR", str(_BOOTCAMP / "docs"))
    os.environ.setdefault("ORACLE_DOCS_CACHE", str(_BOOTCAMP / "outputs" / "cache"))
elif _LOCAL_DOCS.is_dir():                           # the Azure container: documents shipped in the image
    os.environ.setdefault("ORACLE_DOCS_DIR", str(_LOCAL_DOCS))
    os.environ.setdefault("ORACLE_DOCS_CACHE", str(_LOCAL_DOCS / "cache"))   # document vectors made before the build

# Azure Database for MySQL only accepts encrypted connections. With MYSQL_SSL_CA set (the Azure container sets it),
# every InsightDock MySQL connection verifies the server's certificate. Unset (your Mac): nothing changes.
if os.getenv("MYSQL_SSL_CA"):
    import chatbot.db as _db  # noqa: E402

    if not hasattr(_db, "_insightdock_create_engine"):
        _db._insightdock_create_engine = _db.create_engine

        def _tls_create_engine(url, *args, connect_args=None, **kwargs):
            connect_args = dict(connect_args or {}, ssl={"ca": os.environ["MYSQL_SSL_CA"]})
            return _db._insightdock_create_engine(url, *args, connect_args=connect_args, **kwargs)

        _db.create_engine = _tls_create_engine

import chat_app  # noqa: E402
from chatbot import oracle_docs, source_router, web_search  # noqa: E402
from chatbot.config import Settings  # noqa: E402
from chatbot.dashboard import is_dashboard_request  # noqa: E402
from chatbot.llm import ChatModel, ModelError  # noqa: E402
from chatbot.reports import is_report_request  # noqa: E402
from chatbot.service import ChatService  # noqa: E402

LABELS = {source_router.APP: "your data", source_router.ORACLE: "Oracle SH sales database",
          source_router.DOCS: "Oracle documents", source_router.WEB: "the web"}

# Streamlit re-runs this file on every interaction while chat_app stays imported, so keep the true original once.
if not hasattr(chat_app, "_insightdock_connector_selection"):
    chat_app._insightdock_connector_selection = chat_app.connector_selection
_original_connector_selection = chat_app._insightdock_connector_selection


if not hasattr(chat_app, "_insightdock_general_response_kind"):
    chat_app._insightdock_general_response_kind = chat_app._general_response_kind
_original_general_response_kind = chat_app._insightdock_general_response_kind
_SALES_LANGUAGE = re.compile(
    r"\b(?:sales?|sold|sell\w*|revenue|profit\w*|margin|costs?|channels?|products?|categor(?:y|ies)|customers?|"
    r"buyers?|countr(?:y|ies)|regions?|promo\w*|years?|months?|quarters?|most|least|best|worst|trend|growth)\b", re.I)


def _general_response_kind(question, schema):
    """InsightDock's small-talk check knows employee words; on the Oracle SH database sales words count as data."""
    kind = _original_general_response_kind(question, schema)
    if (kind == "general" and source_router.current_source() == source_router.ORACLE
            and _SALES_LANGUAGE.search(question)):
        return None
    return kind


def _build_service(settings: Settings) -> ChatService:
    return ChatService(settings, chat_app._mysql_database(settings))


def connector_selection(settings: Settings) -> Settings:
    """InsightDock's own connector choice, then the source picked for the current question."""
    settings = _original_connector_selection(settings)
    if settings.cloud_mode:
        return settings
    source = source_router.current_source()
    st.sidebar.caption(f"Answering from: **{LABELS[source]}** · picked automatically for each question; "
                       "say “in oracle_sh” or “from the employees database” to choose.")
    return source_router.use_source(settings, source, _build_service)


def _web_text(model, prompt: str, note: str = "") -> str:
    try:
        return web_search.as_markdown(web_search.answer(model, prompt), note)
    except web_search.WebSearchError as exc:
        return f"I couldn't find this in your data, the Oracle documents or on the web ({exc})."


def _route_question(prompt: str) -> None:
    """Pick the source for a new question while InsightDock shows it as 'thinking'; answer docs/web questions here.

    Runs inside InsightDock's own turn (after your question is already on screen). It may end the run early:
    - another data source is needed: switch to it and hand the same question back to InsightDock;
    - a document or web question: answer it here and show the answer.
    """
    try:
        settings = Settings.from_env()
    except ValueError:
        return                                       # InsightDock shows its own setup notice
    if settings.cloud_mode or not settings.openai_consent or not settings.api_key:
        return
    model = oracle_docs.OracleChatModel(settings)
    base = st.session_state.get("base_settings")
    if "service" in st.session_state and (base is None or base.database != oracle_docs.ORACLE_DATABASE):
        source_router.remember_app_tables(st.session_state.service)
    app_settings = (base if base is not None and base.database != oracle_docs.ORACLE_DATABASE
                    else st.session_state.get("_insightdock_services", {}).get(source_router.APP, (None, settings))[1])
    status = st.empty()
    try:
        with status.container(), st.chat_message("assistant"), st.spinner("Thinking…"):
            choice = source_router.cached_route(model, prompt, app_settings)
    except ModelError:
        status.empty()
        return                                       # keep the current source; InsightDock answers as usual
    if choice in {source_router.DOCS, source_router.WEB} and (is_dashboard_request(prompt) or is_report_request(prompt)):
        choice = source_router.current_source()      # dashboards and reports need data, not documents or the web
    if choice in {source_router.APP, source_router.ORACLE}:
        status.empty()
        if choice != source_router.current_source():
            st.session_state[source_router.TARGET_KEY] = choice
            st.session_state.queued_chat_prompt = prompt     # same question, answered from the other database
            st.rerun()
        return                                       # InsightDock writes and runs the SQL as usual
    label = "Searching Oracle’s documents…" if choice == source_router.DOCS else "Searching the web…"
    with status.container(), st.chat_message("assistant"), st.spinner(label):
        if choice == source_router.DOCS:
            try:
                result = oracle_docs.answer(model, prompt)
            except (ModelError, OSError, ValueError) as exc:
                result = {"text": "NOT FOUND", "error": str(exc)}
            if web_search.not_found(result["text"]) and source_router.ORACLE_NAMED.search(prompt):
                # About the SH sample data itself: the web cannot know it, so say so honestly.
                text = ("**Not found** in the Oracle documents (the SH README and Oracle’s FY2026 10-K). "
                        "The SH sample data describes an unnamed sample company, so I can’t answer this "
                        "without guessing.")
            elif web_search.not_found(result["text"]):   # not in Oracle's documents: look it up on the web instead
                text = _web_text(model, prompt, "Not in the Oracle documents, so I searched the web.")
            else:
                text = oracle_docs.as_markdown(result)
        else:                                          # web: general knowledge, places, news, …
            text = _web_text(model, prompt)
    st.session_state.messages.append({"role": "assistant", "text": text})
    st.session_state.messages = st.session_state.messages[-20:]
    chat_app.save_chat()
    st.rerun()


if not hasattr(chat_app, "_insightdock_agent_turn"):
    chat_app._insightdock_agent_turn = chat_app.agent_turn
_original_agent_turn = chat_app._insightdock_agent_turn


@contextmanager
def agent_turn(conversation_id=None):
    """InsightDock's 'thinking' step for a new question, with the source choice in front of it."""
    messages = st.session_state.get("messages") or []
    last = messages[-1] if messages else {}
    if last.get("role") == "user" and last.get("text") and not last.get("attachments"):
        _route_question(last["text"])
    with _original_agent_turn(conversation_id):
        yield


# --- Public demo (INSIGHTDOCK_PUBLIC=true, set in Azure): safe email for anonymous visitors ----------------------
if os.getenv("INSIGHTDOCK_PUBLIC", "").strip().lower() in {"1", "true", "yes"}:
    import threading
    import time

    from chatbot import report_email, report_ui

    if not hasattr(report_ui, "_insightdock_send_report_pdf"):
        report_ui._insightdock_send_report_pdf = report_ui.send_report_pdf
        _email_lock, _email_times = threading.Lock(), []
        _email_limit = int(os.getenv("INSIGHTDOCK_EMAIL_LIMIT_PER_HOUR", "30"))

        def _limited_send(*args, **kwargs):
            """At most N emails an hour from the whole app, so the link can't be used to send spam."""
            with _email_lock:
                now = time.time()
                _email_times[:] = [t for t in _email_times if now - t < 3600]
                if len(_email_times) >= _email_limit:
                    raise report_email.EmailError("The hourly email limit for this demo was reached. "
                                                  "Download the PDF or Excel file instead.")
                _email_times.append(now)
            return report_ui._insightdock_send_report_pdf(*args, **kwargs)

        report_ui.send_report_pdf = _limited_send

        # Visitors share one server: never remember one visitor's recipient address for the next.
        report_email.RecipientStore.read = lambda self, profile_name: ""
        report_email.RecipientStore.save = lambda self, profile_name, email: None


chat_app.connector_selection = connector_selection
chat_app._general_response_kind = _general_response_kind
chat_app.agent_turn = agent_turn
chat_app.ChatModel = oracle_docs.OracleChatModel   # SH notes on oracle_sh questions; faster "low" reasoning
chat_app.main()
