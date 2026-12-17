"""Готові відповіді агентів для тестів."""

REQUEST = """Місткість команди: 13 story points. Команда: Олена, Ігор.
- US-1 (високий) Вхід за email і паролем
- US-2 (високий) Список карток слів
- US-3 (середній) Нагадування про повторення
- US-4 (низький) Темна тема"""

EST = {
    "items": [
        {
            "story_id": "US-1",
            "title": "Вхід",
            "points": 5,
            "rationale": "форма і сесія",
        },
        {"story_id": "US-2", "title": "Картки", "points": 3, "rationale": "CRUD"},
        {
            "story_id": "US-3",
            "title": "Нагадування",
            "points": 5,
            "rationale": "push-сервіс",
        },
        {"story_id": "US-4", "title": "Темна тема", "points": 2, "rationale": "стилі"},
    ]
}
EST_MISSING = {"items": EST["items"][:2]}
PLAN = {
    "sprint_goal": "Перший робочий урок",
    "notes": [],
    "selected": [
        {"story_id": "US-1", "points": 5, "assignee": "Олена"},
        {"story_id": "US-2", "points": 3, "assignee": "Ігор"},
        {"story_id": "US-3", "points": 5, "assignee": "Ігор"},
    ],
    "deferred": ["US-4"],
}
PLAN_OVER = {
    **PLAN,
    "selected": PLAN["selected"]
    + [{"story_id": "US-4", "points": 2, "assignee": "Олена"}],
    "deferred": [],
}
RISKS = {
    "risks": [
        {
            "story_id": "US-3",
            "description": "залежність від push-сервісу",
            "impact": "High",
            "mitigation": "спайк у перший день",
        }
    ]
}
APPROVE = {"decision": "APPROVE", "comments": []}
REVISE = {"decision": "REVISE", "comments": ["розподіли роботу рівномірніше"]}

MARK = {
    "est": "estimation expert",
    "plan": "capacity planner",
    "risk": "risk analyst",
    "sm": "the Scrum Master",
}
