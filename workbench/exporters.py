"""Перетворення результатів команди на артефакти етапу планування."""

import csv
import io
import re
from datetime import date
from pathlib import Path

CSV_COLUMNS = ["story_id", "title", "points", "assignee", "status", "rationale"]


def plan_rows(state: dict) -> list[dict]:
    """Рядки плану: обрані історії (Sprint) і відкладені (Backlog)."""
    est = {i["story_id"]: i for i in (state.get("estimates") or {}).get("items", [])}
    plan = state.get("plan") or {}
    rows = []
    for s in plan.get("selected", []):
        e = est.get(s["story_id"], {})
        rows.append({"story_id": s["story_id"], "title": e.get("title", ""),
                     "points": e.get("points", s.get("points")), "assignee": s.get("assignee", ""),
                     "status": "Sprint", "rationale": e.get("rationale", "")})
    for sid in plan.get("deferred", []):
        e = est.get(sid, {})
        rows.append({"story_id": sid, "title": e.get("title", ""), "points": e.get("points", ""),
                     "assignee": "", "status": "Backlog", "rationale": e.get("rationale", "")})
    return rows


def to_csv(state: dict) -> str:
    """План спринту .csv для імпорту в Jira / YouTrack / таблицю команди."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(plan_rows(state))
    return buffer.getvalue()


def team_load(state: dict) -> dict[str, int]:
    """Сумарні story points на кожного виконавця (для діаграми завантаження)."""
    load: dict[str, int] = {}
    for row in plan_rows(state):
        if row["status"] == "Sprint" and isinstance(row["points"], int):
            load[row["assignee"]] = load.get(row["assignee"], 0) + row["points"]
    return load


def slugify(title: str) -> str:
    """Безпечне ім'я файла: літери (зокрема кирилиця), цифри, пробіли, дефіси."""
    cleaned = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", cleaned)[:80] or "sprint-plan"


def to_vault_note(report: str, run_id: str, reviewer: str) -> str:
    tags = "[sprint-plan, generated, approved]"
    return (f"---\ntags: {tags}\nsource: \"workbench run {run_id}\"\n"
            f"approved_by: \"{reviewer}\"\nupdated: {date.today().isoformat()}\n---\n"
            f"{report}\n")


def save_to_vault(vault: Path, note_text: str, title: str, folder: str = "Inbox") -> Path:
    """Пише нотатку лише в папку Inbox сховища і ніколи не перезаписує наявну."""
    target_dir = (vault / folder).resolve()
    if not target_dir.is_relative_to(vault.resolve()):
        raise ValueError("folder outside the vault")
    target_dir.mkdir(parents=True, exist_ok=True)
    base = slugify(title)
    path, n = target_dir / f"{base}.md", 2
    while path.exists():
        path, n = target_dir / f"{base} ({n}).md", n + 1
    path.write_text(note_text, encoding="utf-8")
    return path
