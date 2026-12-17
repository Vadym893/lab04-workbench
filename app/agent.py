"""Команда планування спринту ЛР 3 + вузол контексту з бази знань ЛР 2."""

import os
from collections.abc import Callable

from google.adk import Context, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import capacity_check, estimate_check, gate, intake, publish, reject

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

KbSearch = Callable[[str], str]


def build_workflow(model: BaseLlm | str, kb_search: KbSearch | None = None) -> Workflow:
    a = build_agents(model)
    analysis = JoinNode(name="analysis")  # чекає на план і ризики

    def retrieve_context(ctx: Context, node_input):
        """Детермінований RAG-крок: правила команди з бази знань до оцінювача."""
        request = ctx.state.get("request", "")
        ctx.state["kb_context"] = kb_search(request) if kb_search else "NOT_FOUND: no knowledge base"
        return node_input

    return Workflow(
        name="sprint_team",
        max_concurrency=2,
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, a["estimator"]),
            (a["estimator"], estimate_check),
            (estimate_check, {"ok": (a["planner"], a["risk"]), "fix": a["estimator"]}),
            (a["planner"], capacity_check),
            (capacity_check, {"ok": analysis, "fix": a["planner"]}),
            (a["risk"], analysis),
            (analysis, a["scrum_master"], gate),
            (gate, {"revise": (a["planner"], a["risk"]), "publish": publish}),
        ],
    )


def gemini() -> Gemini:
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60))
