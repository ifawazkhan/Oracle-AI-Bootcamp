"""Day 4 (experienced) - SOLUTION: Streamlit front end for the assistant.

    streamlit run solutions/experienced/app.py
"""
import streamlit as st

from assistant import ask, ollama_ok

EXAMPLES = ["Which channel had the highest total sales in 2022?",
            "What is the profit margin by product category?",
            "Which SH tables are partitioned?",
            "What were Oracle's total revenues in fiscal 2026?",
            "Who is the CEO of the fictional SH sample company?"]

st.set_page_config(page_title="Ask Oracle SH", page_icon="🔎", layout="wide")
st.title("🔎 Ask Oracle SH: data + documents")
st.caption("Sales data: Oracle's Sales History sample schema (2019-2022). "
           "Documents: Oracle's SH README and Oracle's FY2026 Form 10-K.")

with st.sidebar:
    st.subheader("Status")
    st.write("🟢 Local AI model running" if ollama_ok() else "🟠 Ollama not running: search-only answers")
    st.subheader("Try an example")
    example = st.radio("Examples", EXAMPLES, index=None, label_visibility="collapsed")

question = st.text_input("Ask about 2019-2022 sales or the Oracle documents", value=example or "")
if question:
    with st.spinner("Thinking..."):
        try:
            result = ask(question)
        except Exception as err:
            st.error(f"Could not answer: {err}")
            st.stop()
    st.caption(f"Answered from the **{'sales data' if result['type'] == 'data' else 'documents'}** "
               f"in {result['seconds']} s")
    if result["type"] == "data":
        st.dataframe(result["table"])
        with st.expander("SQL used"):
            st.code(result["sql"], language="sql")
    else:
        st.markdown(result["answer"])
        st.caption("Sources: " + ", ".join(result["sources"]))
