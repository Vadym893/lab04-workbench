"""Сервіс без мережі: підмінні моделі, лексичні ембединги, тимчасові БД."""

import pytest

from tests.fixtures import REQUEST


def test_team_uses_knowledge_base_context(service):
    events = []
    run = service.run_team(REQUEST, on_event=events.append)
    assert run.state["kb_context"].startswith(("<fragment", "NOT_FOUND"))
    assert any(e["node"].startswith("retrieve_context") for e in events)
    assert run.plan_csv.startswith("story_id,title,points,assignee,status,rationale")
    assert run.load == {"Олена": 5, "Ігор": 8}
    assert service.history.get(run.run_id)["stop_reason"] == "approved"


def test_ask_returns_verified_sources(service):
    answer = service.ask("Скільки разів повторюється оплата?")
    assert answer.invalid_citations == []
    assert any(s["label"].startswith("Конвенції бази даних проєкту#") for s in answer.sources)
    assert answer.sources[0]["url"].startswith("obsidian://open?vault=kb-vault&file=")
    assert "](obsidian://open?vault=kb-vault" in answer.linked_text


def test_save_plan_requires_reviewer(service):
    run = service.run_team(REQUEST)
    with pytest.raises(ValueError):
        service.save_plan(run, reviewer=" ")
    path = service.save_plan(run, reviewer="Пасечнік")
    assert path.parent.name == "Inbox"
    assert 'approved_by: "Пасечнік"' in path.read_text(encoding="utf-8")
    assert service.history.get(run.run_id)["saved_path"] == str(path)


def test_rejected_request_has_no_plan_to_save(service):
    run = service.run_team("- US-1 без місткості\n- US-2 теж")
    assert run.plan_csv == "" and run.load == {}
    with pytest.raises(ValueError):
        service.save_plan(run, reviewer="Пасечнік")
