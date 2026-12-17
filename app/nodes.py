"""Детерміновані вузли графа: перевірки і маршрутизація без LLM."""

import re

from google.adk import Context, Event

from .schemas import FIBONACCI

MAX_ESTIMATES = 2  # скільки разів оцінювач може переоцінити беклог
MAX_PLANS = 3  # скільки планів може скласти планувальник (разом із циклом рецензії)
MAX_REQUEST_CHARS = 3000
MIN_STORIES, MAX_STORIES = 2, 15
CAPACITY = re.compile(r"(?:місткість|capacity)\D{0,40}?(\d{1,3})", re.IGNORECASE)
STORY_ID = re.compile(r"\b([A-Z]{2,5}-\d{1,4})\b")


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def parse_request(text: str) -> tuple[int | None, list[str]]:
    """Місткість команди і унікальні ідентифікатори історій у порядку появи."""
    match = CAPACITY.search(text)
    capacity = int(match.group(1)) if match else None
    ids = list(dict.fromkeys(STORY_ID.findall(text)))
    return capacity, ids


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє запит: є місткість і 2-15 історій з ідентифікаторами."""
    text = as_text(node_input).strip()
    ctx.state["estimate_attempts"] = 0
    ctx.state["plans"] = 0
    ctx.state["estimate_feedback"] = ""
    ctx.state["plan_feedback"] = ""
    ctx.state["capacity_issues"] = []
    if len(text) > MAX_REQUEST_CHARS:
        return Event(
            route="reject", output=f"Запит довший за {MAX_REQUEST_CHARS} символів."
        )
    capacity, ids = parse_request(text)
    if capacity is None or not 1 <= capacity <= 200:
        return Event(
            route="reject",
            output="Вкажіть місткість команди, наприклад «Місткість: 30 story points».",
        )
    if not MIN_STORIES <= len(ids) <= MAX_STORIES:
        return Event(
            route="reject",
            output=f"Потрібно {MIN_STORIES}-{MAX_STORIES} історій з ідентифікаторами "
            f"на зразок US-1, отримано {len(ids)}.",
        )
    ctx.state["request"] = text
    ctx.state["capacity"] = capacity
    ctx.state["story_ids"] = ids
    return Event(route="ok", output=text)


def estimate_issues(estimates: dict, story_ids: list[str]) -> list[str]:
    """Кожна історія оцінена рівно один раз значенням з ряду Фібоначчі."""
    items = (estimates or {}).get("items") or []
    issues = []
    got = [i.get("story_id") for i in items]
    missing = [s for s in story_ids if s not in got]
    extra = [s for s in got if s not in story_ids]
    dupes = sorted({s for s in got if got.count(s) > 1})
    if missing:
        issues.append(f"Не оцінено історії: {', '.join(missing)}.")
    if extra:
        issues.append(f"Оцінено історії, яких немає в беклозі: {', '.join(extra)}.")
    if dupes:
        issues.append(f"Повторні оцінки: {', '.join(dupes)}.")
    for i in items:
        if i.get("points") not in FIBONACCI:
            issues.append(
                f"{i.get('story_id')}: {i.get('points')} не з ряду Фібоначчі."
            )
    return issues


def estimate_check(ctx: Context, node_input) -> Event:
    """Guardrail після оцінювача: неповні оцінки повертаємо без витрат на інших агентів."""
    ctx.state["estimate_attempts"] = ctx.state.get("estimate_attempts", 0) + 1
    issues = estimate_issues(node_input or {}, ctx.state.get("story_ids", []))
    if issues and ctx.state["estimate_attempts"] < MAX_ESTIMATES:
        ctx.state["estimate_feedback"] = "Виправ оцінки: " + " ".join(issues)
        return Event(route="fix", output=issues)
    ctx.state["estimate_issues"] = issues
    return Event(route="ok", output=node_input)


def capacity_issues(plan: dict, estimates: dict, capacity: int) -> list[str]:
    """Обов'язкова перевірка варіанта: сума story points не перевищує місткість."""
    points = {i["story_id"]: i["points"] for i in (estimates or {}).get("items", [])}
    selected = (plan or {}).get("selected") or []
    issues = []
    ids = [s.get("story_id") for s in selected]
    for sid in sorted({s for s in ids if ids.count(s) > 1}):
        issues.append(f"{sid} обрано двічі.")
    for s in selected:
        sid = s.get("story_id")
        if sid not in points:
            issues.append(f"{sid} немає серед оцінених історій.")
        elif s.get("points") != points[sid]:
            issues.append(
                f"{sid}: у плані {s.get('points')} SP, а в оцінці {points[sid]} SP."
            )
        if not str(s.get("assignee", "")).strip():
            issues.append(f"{sid}: не призначено виконавця.")
    total = sum(points.get(s.get("story_id"), s.get("points") or 0) for s in selected)
    if total > capacity:
        issues.append(f"Сума {total} SP перевищує місткість {capacity} SP.")
    deferred = set((plan or {}).get("deferred") or [])
    for sid in sorted(deferred & set(ids)):
        issues.append(f"{sid} одночасно в спринті і серед відкладених.")
    if not selected:
        issues.append("Не обрано жодної історії.")
    return issues


def plan_points(plan: dict, estimates: dict) -> int:
    points = {i["story_id"]: i["points"] for i in (estimates or {}).get("items", [])}
    return sum(points.get(s["story_id"], 0) for s in (plan or {}).get("selected", []))


def capacity_check(ctx: Context, node_input) -> Event:
    """Після планувальника: план понад місткість повертається без витрат на Scrum Master."""
    ctx.state["plans"] = ctx.state.get("plans", 0) + 1
    issues = capacity_issues(
        node_input or {}, ctx.state.get("estimates") or {}, ctx.state.get("capacity", 0)
    )
    if issues and ctx.state["plans"] < MAX_PLANS:
        ctx.state["plan_feedback"] = "Виправ план: " + " ".join(issues)
        return Event(route="fix", output=issues)
    ctx.state["capacity_issues"] = issues  # на останній спробі лише фіксуємо
    return Event(route="ok", output=node_input)


def gate(ctx: Context, node_input) -> Event:
    """Рішення Scrum Master + ліміт ітерацій -> куди йти далі."""
    verdict = node_input or {}
    if ctx.state.get(
        "capacity_issues"
    ):  # план з порушенням місткості не може бути погоджений
        ctx.state["stop_reason"] = "capacity_violation"
        return Event(route="publish", output=verdict)
    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if ctx.state.get("plans", 0) >= MAX_PLANS:
        ctx.state["stop_reason"] = "max_plans"
        return Event(route="publish", output=verdict)
    ctx.state["plan_feedback"] = "; ".join(verdict.get("comments", []))
    return Event(route="revise", output=verdict)


def render_report(state: dict) -> str:
    """Збирає підсумковий Markdown-план спринту зі стану сесії."""
    est = {i["story_id"]: i for i in (state.get("estimates") or {}).get("items", [])}
    plan = state.get("plan") or {}
    risks = (state.get("risks") or {}).get("risks", [])
    verdict = state.get("verdict") or {}
    capacity = state.get("capacity", "?")
    total = plan_points(plan, state.get("estimates") or {})
    lines = [
        "# План спринту",
        "",
        f"**Мета спринту:** {plan.get('sprint_goal', '')}",
        "",
        f"**Завантаження:** {total} SP з {capacity} SP місткості.",
        "",
        "## Обрані історії",
        "| ID | Історія | SP | Виконавець |",
        "|---|---|---|---|",
        *[
            f"| {s['story_id']} | {est.get(s['story_id'], {}).get('title', '')} | "
            f"{est.get(s['story_id'], {}).get('points', s.get('points'))} | {s.get('assignee', '')} |"
            for s in plan.get("selected", [])
        ],
        "",
        "## Відкладені історії",
        *[
            f"- {sid} ({est.get(sid, {}).get('points', '?')} SP)"
            for sid in plan.get("deferred", [])
        ],
        "",
        "## Оцінки",
        *[
            f"- {sid}: {e['points']} SP — {e.get('rationale', '')}"
            for sid, e in est.items()
        ],
        "",
        "## Ризики",
        *[
            f"- **{r['impact']}** {r['story_id']}: {r['description']} → {r['mitigation']}"
            for r in risks
        ],
        "",
        "## Примітки",
        *[f"- {n}" for n in plan.get("notes", [])],
        "",
        "## Рішення",
        f"{verdict.get('decision', '?')} після {state.get('plans', 0)} планів "
        f"(причина зупинки: {state.get('stop_reason', '?')}).",
    ]
    if verdict.get("decision") != "APPROVE" and verdict.get("comments"):
        lines += [
            "",
            "Невиконані зауваження:",
            *[f"- {c}" for c in verdict["comments"]],
        ]
    if state.get("capacity_issues"):
        lines += [
            "",
            "Порушення місткості:",
            *[f"- {i}" for i in state["capacity_issues"]],
        ]
    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    return Event(message=f"Запит відхилено: {node_input}", output=None)
