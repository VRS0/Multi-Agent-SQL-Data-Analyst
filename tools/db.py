import re
import sqlite3
from pathlib import Path

import pandas as pd

from config import MAX_ROWS
from tools.checks import is_safe_sql


def connect_readonly(db_path):
    db_path = Path(db_path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(db_path, uri=True)


def get_schema(db_path):
    with connect_readonly(db_path) as conn:
        tables = conn.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
        """).fetchall()

    return "\n".join(row[0] for row in tables if row[0])


def get_schema_with_samples(db_path, sample_limit=3):
    with connect_readonly(db_path) as conn:
        tables = conn.execute("""
            SELECT name, sql
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
        """).fetchall()

        schema = []

        for name, create_sql in tables:
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{name}"'
            ).fetchone()[0]

            samples = conn.execute(
                f'SELECT * FROM "{name}" LIMIT ?',
                (sample_limit,)
            ).fetchall()

            schema.append(
                f"{create_sql}\nRows: {count}\nSamples: {samples}"
            )

    return "\n\n".join(schema)


def get_tables(db_path):
    with connect_readonly(db_path) as conn:
        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        result = []

        for (name,) in tables:
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{name}"'
            ).fetchone()[0]

            columns = conn.execute(
                f'PRAGMA table_info("{name}")'
            ).fetchall()

            result.append({
                "table": name,
                "rows": count,
                "columns": [column[1] for column in columns]
            })

    return result


def run_query(db_path, sql, max_rows=MAX_ROWS):
    safe, error = is_safe_sql(sql)

    if not safe:
        raise ValueError(error)

    with connect_readonly(db_path) as conn:
        cursor = conn.execute(sql)

        if cursor.description is None:
            return [], [], False

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(max_rows + 1)

    return columns, rows[:max_rows], len(rows) > max_rows


def run_sql(db_path, sql):
    _, rows, _ = run_query(db_path, sql)
    return rows


def load_csvs(files, db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        for file in files:
            table = re.sub(
                r"\W+", "_", Path(file.name).stem.lower()
            ).strip("_") or "data"

            if table[0].isdigit():
                table = f"t_{table}"

            data = pd.read_csv(file)
            data.columns = data.columns.str.strip().str.replace(
                r"\s+", "_", regex=True
            )

            data.to_sql(table, conn, index=False, if_exists="replace")

    return True