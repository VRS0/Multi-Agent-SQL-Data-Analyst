from llm import llm

MAX_ROWS_SENT = 25

system_prompt = (
    "You are a clear, concise business data analyst. "
    "Answer the question using ONLY the numbers in the query result table. "
    "Do not invent totals, percentages, or extra facts."
)

def result_to_text(column_names, rows, truncated=False):
    """Format SQL rows as a compact pipe delimited table."""

    lines = [" | ".join(column_names)]

    for row in rows[:MAX_ROWS_SENT]:
        lines.append(" | ".join(str(v) for v in row))

    if len(rows) > MAX_ROWS_SENT or truncated:
        lines.append(f"Showing first {min(len(rows), MAX_ROWS_SENT)} rows")
    return "\n".join(lines)


def narrate(question, column_names, rows, unknown_numbers=None, previous_story=None, truncated=False, llm_fn=llm):
    """Summarize the SQL result into a grounded answer"""
    
    table_text = result_to_text(column_names, rows, truncated=truncated)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Question: {question}\n\nResult:\n{table_text}"},
    ]

    if unknown_numbers and previous_story:
        bad = ", ".join(str(n) for n in sorted(unknown_numbers))
        messages.append({"role": "assistant", "content": previous_story})
        messages.append(
            {
                "role": "user",
                "content": f"Your answer included numbers not in the result ({bad}). Rewrite using only exact values from the table.",
            }
        )

    return llm_fn(messages)