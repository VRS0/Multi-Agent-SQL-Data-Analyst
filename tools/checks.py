import re

def is_safe_sql(sql):
    sql = (sql or "").strip().rstrip(";").strip()

    if not sql:
        return False, "Empty SQL query."

    if ";" in sql:
        return False, "Only one SQL statement is allowed."

    if not re.match(r"^(SELECT|WITH)\b", sql, re.IGNORECASE):
        return False, "Only SELECT queries are allowed."

    forbidden = r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM)\b"

    if re.search(forbidden, sql, re.IGNORECASE):
        return False, "Unsafe SQL operation detected."

    return True, ""


def narration_is_grounded(story, rows):
    numbers = set()

    for row in rows:
        for value in row:
            if isinstance(value, (int, float)):
                numbers.add(float(value))

    numbers.add(float(len(rows)))

    for number in re.findall(r"\d+(?:\.\d+)?", story):
        value = float(number)

        if not any(round(value, 2) == round(n, 2) for n in numbers):
            return False, {value}

    return True, set()