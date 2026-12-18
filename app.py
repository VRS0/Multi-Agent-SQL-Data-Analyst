
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

from config import DB_PATH
from graph import ask
from llm import usage
from tools.db import get_tables, load_csvs
from agents.chart_agent import make_chart


st.set_page_config(page_title="Multi-Agent SQL Data Analyst", layout="wide")
st.title("SQL Data Analyst")


if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.temp_dir = tempfile.mkdtemp()


with st.sidebar:
    source = st.radio("Data source", ["CSV Files", "SQLite Database"])
    db_path = DB_PATH

    if source == "CSV Files":
        files = st.file_uploader("Upload CSV files", type="csv", accept_multiple_files=True)

        if files:
            db_path = Path(st.session_state.temp_dir) / "upload.db"
            file_ids = [(f.name, f.size) for f in files]

            if st.session_state.get("loaded_files") != file_ids:
                load_csvs(files, db_path)
                st.session_state.loaded_files = file_ids

    else:
        db_file = st.file_uploader("Upload database", type=["db", "sqlite"])

        if db_file:
            db_path = Path(st.session_state.temp_dir) / "uploaded.db"
            file_id = (db_file.name, db_file.size)

            if st.session_state.get("loaded_db") != file_id:
                db_path.write_bytes(db_file.getvalue())
                st.session_state.loaded_db = file_id

    st.subheader("Tables")

    if Path(db_path).exists():
        for table in get_tables(db_path):
            with st.expander(f"{table['table']} ({table['rows']} rows)"):
                st.write(", ".join(table["columns"]))

    st.divider()
    st.caption(f"LLM calls: {usage['calls']} | Cache hits: {usage['cache_hits']} | Tokens: {usage['tokens']}")

    if st.button("New chat"):
        st.session_state.messages = []
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()


def show_answer(message, number):
    result = message["result"]
    st.write(result["Explanation"])

    rows = result.get("Rows")
    columns = result.get("Column_names")

    if result.get("Route") != "answerable" or not rows or not columns:
        return

    if result["Chart_type"] == "kpi":
        value = rows[0][0]
        st.metric(columns[0], f"{value:,.2f}" if isinstance(value, float) else value)

    elif result["Chart_type"] != "none":
        chart = make_chart(message["question"], columns, rows)
        if chart:
            st.plotly_chart(chart, use_container_width=True)

    data = pd.DataFrame(rows, columns=columns)

    with st.expander("SQL & data"):
        st.code(result["SQL"], language="sql")
        st.dataframe(data, use_container_width=True)
        st.download_button("Download CSV", data.to_csv(index=False), "result.csv", key=f"download_{number}")


if Path(db_path).exists():
    question = st.chat_input("Ask a question about your data...")

    if question:
        st.session_state.messages.append({"role": "user", "content": question})

        with st.spinner("Thinking..."):
            result = ask(question, db_path=db_path, thread_id=st.session_state.thread_id)

        st.session_state.messages.append({
            "role": "assistant",
            "question": question,
            "result": result
        })
else:
    st.info("Upload CSV files or a SQLite database to get started.")


for number, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.write(message["content"])
        else:
            show_answer(message, number)