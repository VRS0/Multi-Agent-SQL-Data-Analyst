
from pydantic import BaseModel, Field
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, END, StateGraph

from config import DB_PATH, MAX_NARRATE_ATTEMPTS, MAX_SQL_ATTEMPTS
from llm import llm

from tools.db import get_schema_with_samples, run_query
from tools.checks import narration_is_grounded

from agents.planner_agent import plan_question
from agents.sql_agent import generate_sql
from agents.narrator_agent import narrate
from agents.chart_agent import choose_chart_type


class State(BaseModel):
    """Shared state across the workflow"""
    Question: str
    Resolved_question: str = ""
    Plan: str = ""
    Route: str = "answerable"
    Db_path: str = ""
    Schema_text: str = ""
    History: list[dict[str, str]] = Field(default_factory=list)
    SQL: str = ""
    Error: str = ""
    Attempts: int = 0
    Column_names: list[str] = Field(default_factory=list)
    Rows: list = Field(default_factory=list)
    Truncated: bool = False
    Explanation: str = ""
    Narrate_attempts: int = 0
    Unknown_numbers: list[float] = Field(default_factory=list)
    Is_grounded: bool = False
    Chart_type: str = "none"


def build_graph(llm_fn=llm, use_checkpointer=True):

    #Node 1 : Plan the question 
    def plan_node(state: State):
        result = plan_question(
            state.Question,
            state.Schema_text,
            history=state.History,
            llm_fn=llm_fn
        )

        if result["status"] != "answerable":
            return {
                "Route": result["status"],
                "Resolved_question": result["question"],
                "Plan": result["plan"],
                "Explanation": result["plan"] or "Please clarify your question using the available tables.",
            }

        return {
            "Route": "answerable",
            "Resolved_question": result["question"],
            "Plan": result["plan"]
        }

    def route_after_plan(state: State):
        return "sql" if state.Route == "answerable" else "done"

    #Node 2 : Generate the SQL Query
    def write_sql(state: State):
        q = state.Resolved_question or state.Question

        sql = generate_sql(
            q,
            state.Schema_text,
            plan=state.Plan,
            previous_sql=state.SQL or None,
            error=state.Error or None,
            llm_fn=llm_fn,
        )

        return {"SQL": sql,"Attempts": state.Attempts + 1}

    # Node 3 : Run the Query
    def run_sql_node(state: State):
        try:
            cols, rows, truncated = run_query(state.Db_path, state.SQL)

        except Exception as e:
            return {
                "Error": str(e),
                "Column_names": [],
                "Rows": [],
                "Truncated": False
            }

        if not rows:
            return {
                "Error": "The query returned no rows. Check filter values and joins.",
                "Column_names": cols,
                "Rows": [],
                "Truncated": False,
            }

        return {
            "Error": "",
            "Column_names": cols,
            "Rows": rows,
            "Truncated": truncated
        }

    def should_retry_sql(state: State):
        if state.Error and state.Attempts < MAX_SQL_ATTEMPTS:
            return "retry"

        return "explain"

    # Node 4 : Explain if There is no Errors Returned 
    def explain(state: State):
        if not state.Rows:
            return {
                "Explanation": f"No answer found. Last problem: {state.Error}",
                "Is_grounded": False
            }

        question = state.Resolved_question or state.Question

        story = narrate(
            question,
            state.Column_names,
            state.Rows,
            unknown_numbers=state.Unknown_numbers or None,
            previous_story=state.Explanation or None,
            truncated=state.Truncated,
            llm_fn=llm_fn,
        )

        grounded, unknown = narration_is_grounded(story, state.Rows)

        return {
            "Explanation": story,
            "Narrate_attempts": state.Narrate_attempts + 1,
            "Unknown_numbers": sorted(unknown),
            "Is_grounded": grounded,
        }

    def should_retry_narration(state: State):
        if state.Rows and not state.Is_grounded and state.Narrate_attempts < MAX_NARRATE_ATTEMPTS:
            return "retry"

        return "visualize"

    # Node 5 : Visualization
    def visualize(state: State):
        question = state.Resolved_question or state.Question

        chart_type = choose_chart_type(question, state.Column_names,state.Rows)

        new_history = [
            *state.History[-6:],
            {"role": "user", "content": question},
            {"role": "assistant", "content": state.Explanation}
        ]

        return {
            "Chart_type": chart_type,
            "History": new_history
        }

    builder = StateGraph(State)

    builder.add_node("plan", plan_node)
    builder.add_node("write_sql", write_sql)
    builder.add_node("run_query", run_sql_node)
    builder.add_node("explain", explain)
    builder.add_node("visualize", visualize)

    builder.add_edge(START, "plan")

    builder.add_conditional_edges("plan",route_after_plan,{"sql": "write_sql", "done": END})

    builder.add_edge("write_sql", "run_query")

    builder.add_conditional_edges("run_query",should_retry_sql,{"retry": "write_sql", "explain": "explain"})

    builder.add_conditional_edges("explain",should_retry_narration,{"retry": "explain", "visualize": "visualize"})

    builder.add_edge("visualize", END)

    return builder.compile(checkpointer=MemorySaver() if use_checkpointer else None)


app = build_graph()


def ask(question, db_path=DB_PATH, thread_id="default", history=None, graph_app=None):

    target = graph_app or app
    cfg = {"configurable": {"thread_id": thread_id}}

    if history is None and target.checkpointer is not None:
        prior = target.get_state(cfg)

        history = list(
            prior.values.get("History", [])
        ) if prior and prior.values else []

    start = State(
        Question=question,
        Db_path=str(db_path),
        Schema_text=get_schema_with_samples(db_path),
        History=history or [],
    )

    kwargs = {"config": cfg} if target.checkpointer is not None else {}

    final = State(**target.invoke(start, **kwargs))

    return {
        "Route": final.Route,
        "Plan": final.Plan,
        "SQL": final.SQL,
        "Rows": final.Rows,
        "Column_names": final.Column_names,
        "Explanation": final.Explanation,
        "Is_grounded": final.Is_grounded,
        "Attempts": final.Attempts,
        "Narrate_attempts": final.Narrate_attempts,
        "Chart_type": final.Chart_type,
    }