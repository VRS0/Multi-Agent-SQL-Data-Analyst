import re
from llm import llm

system_prompt = (
    "You are a SQLite expert. Given a schema, an optional plan, and a question, "
    "reply with ONE read-only SQLite query only (SELECT or WITH). No explanation, no markdown."
)


def clean_sql(text):
    """Strip markdown fences and normalize the query"""
    text = re.sub(r"```(?:sql)?", "", text, flags=re.IGNORECASE).replace("```", "").strip()
    
    return text.rstrip(";") + ";" if text else ""


def generate_sql(question, schema, plan="", previous_sql=None, error=None, llm_fn=llm):
    """Generate a SQL Query"""
    prompt = f"Schema:\n{schema}\n\n"
    if plan:
        prompt += f"Plan:\n{plan}\n\n"
    prompt += f"Question: {question}"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]

    if previous_sql and error:
        messages.append({"role": "assistant", "content": previous_sql})
        messages.append(
            {
                "role": "user",
                "content": f"That query failed or looked wrong:\n{error}\n\nFix it. Reply with ONE SQLite query only.",
            }
        )

    return clean_sql(llm_fn(messages))

