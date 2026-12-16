"""Day 4 (experienced) - STARTER: Streamlit front end.

    streamlit run experienced/app.py

TODO: show which path answered (data or documents), add example questions in the sidebar,
and show whether Ollama is running.
"""
import streamlit as st

from assistant import ask

st.set_page_config(page_title="Ask Oracle SH", page_icon="🔎")
st.title("🔎 Ask Oracle SH: data + documents")
question = st.text_input("Ask about 2019-2022 sales or the Oracle documents")
if question:
    with st.spinner("Thinking..."):
        try:
            result = ask(question)
        except Exception as err:
            st.error(f"Could not answer: {err}")
            st.stop()
    if result["type"] == "data":
        st.code(result["sql"], language="sql")
        st.dataframe(result["table"])
    else:
        st.markdown(result["answer"])
        st.caption("Sources: " + ", ".join(result["sources"]))
