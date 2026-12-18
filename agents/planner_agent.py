from llm import llm
import json
import re

system_prompt = """You are a data analytics planner.
Given a SQLite schema, recent chat history, and a user question, reply with JSON only:
{
  "status": "answerable" | "ambiguous" | "off_topic",
  "question": "standalone version of the user's question using history if needed",
  "plan": "1-2 sentence SQL plan (tables, joins, filters), or a polite clarification/refusal if not answerable"
}"""

def clean_output(raw_output):
    return re.sub(r"```(?:json)?|```", "", raw_output).strip()

def plan_question(question, schema, history = None, llm_fn = llm):
    """Preview the history and plan the questioning"""
    history_block = ""

    if history:
        recent = []
        for m in history:
            recent.append(f"m{m['role']}: {m['content']}")
        
        history_block = "Recent chat:\n" + "\n".join(recent)+"\n\n"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user","content": f"Schema:\n{schema}\n\n{history_block} Question: {question} "},
    ]

    raw_output = llm_fn(messages, max_tokens = 300)
    cleaned_output = clean_output(raw_output)

    try:
        data = json.loads(cleaned_output)
    except json.JSONDecodeError:
        return {"status": "answerable", "question": question, "plan":""}
    
    status =  str(data.get("status","answerable")).lower().strip()

    if status not in {"answerable", "ambiguous", "off-topic"}:
        status = "answerable"
    
    return {
        "status":status,
        "question": (data.get("question") or question).strip(),
        "plan": (data.get("plan") or "").strip(),
    }