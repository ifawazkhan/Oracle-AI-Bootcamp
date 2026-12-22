#!/bin/zsh
# InsightDock on http://127.0.0.1:8501 with the Oracle add-on (documents + "Oracle SH sales data" switch).
# Same app, same .env as before; chat_app.py is unchanged. To run without the add-on: streamlit run chat_app.py
cd "$(dirname "$0")"
exec /Library/Frameworks/Python.framework/Versions/3.14/bin/python3 -m streamlit run oracle_app.py \
  --server.address 127.0.0.1 --server.port 8501 --server.headless true
