"""Сервісний шар: усе, що вміє робоче місце, без залежності від інтерфейсу."""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

from .exporters import save_to_vault, team_load, to_csv, to_vault_note
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

load_dotenv()  # GEMINI_MODEL і шляхи до читання app.agent

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")


@dataclass
class Answer:
    run_id: str
    text: str
    sources: list[dict]  # [{"label": "Рівні ізоляції#Read Committed", "path": "...", "url": "obsidian://..."}]
    invalid_citations: list[str]
    result: RunResult

    @property
    def linked_text(self) -> str:
        """[[Нотатка#Розділ]] у відповіді -> посилання, що відкриває нотатку в Obsidian."""
        urls = {s["label"]: s["url"] for s in self.sources}
        return CITATION.sub(
            lambda m: f"[{m.group(1)}]({urls[m.group(1)]})" if m.group(1) in urls else m.group(0),
            self.text)


@dataclass
class TeamRun:
    run_id: str
    state: dict
    report: str
    plan_csv: str
    load: dict[str, int]
    result: RunResult


class WorkbenchService:
    def __init__(self, team_agent, kb_agent, history: HistoryStore,
                 vault: Path | None = None, vault_name: str = ""):
        self.team_agent, self.kb_agent = team_agent, kb_agent
        self.history, self.vault, self.vault_name = history, vault, vault_name

    def obsidian_url(self, path: str) -> str:
        """URI, що відкриває нотатку в застосунку Obsidian."""
        return f"obsidian://open?vault={quote(self.vault_name)}&file={quote(path)}"

    # UC1
    def ask(self, question: str, on_event: OnEvent | None = None) -> Answer:
        result = run_agent(self.kb_agent, question, on_event)
        found = {}
        for output in result.tool_outputs:
            for label, path in SOURCE.findall(output):
                found[label] = path
        cited = CITATION.findall(result.final_text)
        known_notes = {label.split("#")[0] for label in found}
        invalid = sorted({c for c in cited if c not in found and c.split("#")[0] not in known_notes})
        sources = [{"label": label, "path": path, "url": self.obsidian_url(path)}
                   for label, path in found.items()]
        run_id = self.history.add("ask", question, result.final_text,
                                  sum(result.llm_calls.values()), result.tokens, result.seconds,
                                  details={"sources": list(found), "invalid": invalid})
        return Answer(run_id, result.final_text, sources, invalid, result)

    # UC2 + UC3
    def run_team(self, request: str, on_event: OnEvent | None = None) -> TeamRun:
        result = run_agent(self.team_agent, request, on_event)
        state = result.state
        report = state.get("report") or result.final_text
        run_id = self.history.add("team", request, report, sum(result.llm_calls.values()),
                                  result.tokens, result.seconds, state.get("stop_reason", ""),
                                  details={"plans": state.get("plans"),
                                           "llm_calls": result.llm_calls})
        csv_text = to_csv(state) if state.get("plan") else ""
        return TeamRun(run_id, state, report, csv_text, team_load(state), result)

    # UC4
    def save_plan(self, run: TeamRun, reviewer: str) -> Path:
        """Людина підтвердила план: він стає нотаткою бази знань."""
        if not self.vault:
            raise RuntimeError("vault is not configured")
        if not reviewer.strip():
            raise ValueError("reviewer name is required")
        if not run.state.get("plan"):
            raise ValueError("the run has no sprint plan to save")
        note = to_vault_note(run.report, run.run_id, reviewer.strip())
        path = save_to_vault(self.vault, note, f"План спринту {date.today().isoformat()}")
        self.history.mark_saved(run.run_id, str(path))
        return path

    # UC5
    def rate(self, run_id: str, positive: bool) -> None:
        self.history.rate(run_id, int(positive))


def build_service() -> WorkbenchService:
    """Робоча конфігурація з .env: Gemini, Chroma, сховище Obsidian, SQLite."""
    import os

    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.tools import build_tools

    tools = build_tools()
    team = build_workflow(gemini(), kb_search=tools.search_knowledge)
    assistant = build_kb_assistant(gemini(), tools)
    history = HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db"))
    return WorkbenchService(team, assistant, history, tools.vault,
                            os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name))
