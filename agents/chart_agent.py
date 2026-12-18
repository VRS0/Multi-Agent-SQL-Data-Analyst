
import re
import pandas as pd
import plotly.express as px


def is_date(value):
    if not isinstance(value, str):
        return False
        
    return bool(re.match(r"^\d{4}-\d{2}", value) or re.match(r"^\d{2}/\d{2}/\d{4}", value))


def choose_chart_type(question, column_names, rows):
    """Determine the Chart type based on columns and rows available"""
    if len(column_names) != 2 or len(rows) < 2:
        return "none"

    label, value = rows[0]

    if not isinstance(value, (int, float)):
        return "none"

    if is_date(str(label)):
        return "line"

    return "bar"


def make_chart(question, column_names, rows):
    chart_type = choose_chart_type(question, column_names, rows)

    if chart_type == "none":
        return None

    data = pd.DataFrame(rows, columns=column_names)

    x_column, y_column = column_names

    if chart_type == "line":
        data[x_column] = pd.to_datetime(
            data[x_column],
            dayfirst=True,
            errors="coerce"
        )

        data = data.dropna(subset=[x_column, y_column])
        data = data.sort_values(x_column)

        fig = px.line(
            data,
            x=x_column,
            y=y_column,
            title=question,
            markers=True
        )

    else:
        fig = px.bar(
            data,
            x=x_column,
            y=y_column,
            title=question,
            text_auto=".2s"
        )

    fig.update_layout(
        template="plotly_white",
        title_x=0.02,
        hovermode="closest",
        showlegend=False
    )

    return fig