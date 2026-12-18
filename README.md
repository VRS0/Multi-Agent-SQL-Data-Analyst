# SQL Multi-Agent Data Analyst

A conversational data analytics assistant built with **LangGraph**, **Groq**, **SQLite**, **Plotly**, and **Streamlit**. Ask questions in plain English against a SQLite database or uploaded CSV files, and the system plans the query, writes and validates read-only SQL, checks that its written summary contains no hallucinated numbers, and renders interactive charts.

---

## How It Works

Every question flows through a stateful 5-node **LangGraph** pipeline (`graph.py`) with per-thread conversation memory (`MemorySaver`):

```text
User Question
     │
     ▼
1. Planner Agent (agents/planner_agent.py)
     ├─ Classifies intent: answerable | ambiguous | off_topic
     ├─ Rewrites follow-ups into standalone questions using chat history
     └─ Produces a 1–2 sentence SQL plan (if not answerable -> stops early)
     │
     ▼
2. SQL Agent (agents/sql_agent.py) ◄──────────────┐
     └─ Generates a single read-only SQLite query  │
     │                                             │ Retry up to 3x on SQL
     ▼                                             │ error or 0-row result
3. SQL Execution & Guardrails (tools/db.py, checks.py)
     ├─ Validates read-only SELECT / WITH query    │
     └─ Executes in SQLite ?mode=ro (max 500 rows) ┘
     │
     ▼
4. Narrator Agent (agents/narrator_agent.py) ◄─────┐
     ├─ Summarizes up to 25 rows in plain English  │ Retry up to 2x if any
     └─ Grounding check verifies all numbers exist ┘ number is ungrounded
     │
     ▼
5. Chart Agent (agents/chart_agent.py)
     └─ Picks line (date + metric) or bar (category + metric) via Plotly
```

---

## Key Features

- **Multi-Turn Memory**: Remembers recent conversation turns per `thread_id` so follow-up questions resolve naturally.
- **CSV Upload Support**: Upload one or more CSVs from the Streamlit sidebar; column names are sanitized and loaded into a temporary SQLite database (`upload.db`).
- **Read-Only SQL Safety**: Enforces single-statement `SELECT` / `WITH` queries, blocks mutating/system keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `PRAGMA`, `ATTACH`, etc.), and connects to SQLite with `?mode=ro`.
- **Self-Correction Loops**:
  - **SQL Retry**: Feeds execution errors or empty-result feedback back to the SQL agent (up to `MAX_SQL_ATTEMPTS = 3`).
  - **Numeric Grounding**: Extracts all numbers from the generated explanation and retries if any number is missing from the query output or row count (up to `MAX_NARRATE_ATTEMPTS = 2`).
- **Disk Caching & Rate-Limit Resilience**: Caches identical Groq LLM calls on disk (`llm_cache/`) via `diskcache` and retries `RateLimitError` with exponential backoff while tracking calls, cache hits, and tokens in the UI.

---

## Project Structure

```text
SQL Multi Agent DA/
├── app.py                     # Streamlit chat UI, CSV uploader, chart/table rendering
├── graph.py                   # LangGraph StateGraph definition and ask() entrypoint
├── config.py                  # Paths, model settings, retry and row limits
├── llm.py                     # Groq client wrapper with diskcache and retry logic
├── requirements.txt           # Python dependencies
├── agents/
│   ├── planner_agent.py       # Intent routing, follow-up resolution, query planning
│   ├── sql_agent.py           # Read-only SQLite query generation
│   ├── narrator_agent.py      # Concise, data-grounded natural language summary
│   └── chart_agent.py         # Heuristic chart selection and Plotly rendering
└── tools/
    ├── db.py                  # Read-only SQLite helpers, schema sampling, CSV ingestion
    └── checks.py              # SQL safety validator and numeric grounding check
```

---

## Configuration & Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Environment Variables (`.env`)
| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | Yes | — | API key used by the `groq` SDK |
| `LLM_MODEL` | No | `openai/gpt-oss-120b` | Model name passed to Groq chat completions |

Other defaults in `config.py`:
- `DB_PATH`: `data/shop.db` ~ (Removed) X
- `MAX_SQL_ATTEMPTS`: `3`
- `MAX_NARRATE_ATTEMPTS`: `2`
- `MAX_ROWS`: `500` (25 rows sent to the Narrator LLM)

### 3. Run the App
```bash
streamlit run app.py
```

---

## Usage

1. Launch the Streamlit app and either use the configured default SQLite database (`data/shop.db`) or upload CSV files via the sidebar.
2. Inspect loaded tables, row counts, and columns in the sidebar.
3. Ask questions in the chat input.
4. Expand **SQL & data** under any response to view the generated SQL, inspect the full DataFrame, or download results as CSV.
