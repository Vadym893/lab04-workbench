import csv
import io

import pytest

from eval.sus import sus_score
from tests.fixtures import EST, PLAN
from workbench.exporters import save_to_vault, slugify, team_load, to_csv
from workbench.storage import HistoryStore

STATE = {"estimates": EST, "plan": PLAN}


def test_csv_export_has_sprint_and_backlog_rows():
    rows = list(csv.DictReader(io.StringIO(to_csv(STATE))))
    assert [r["status"] for r in rows] == ["Sprint", "Sprint", "Sprint", "Backlog"]
    assert sum(int(r["points"]) for r in rows if r["status"] == "Sprint") == 13


def test_team_load():
    assert team_load(STATE) == {"Олена": 5, "Ігор": 8}


def test_save_never_overwrites_and_stays_in_inbox(tmp_path):
    first = save_to_vault(tmp_path, "a", "План / спринту")
    second = save_to_vault(tmp_path, "b", "План / спринту")
    assert first.name == "План спринту.md" and second.name == "План спринту (2).md"
    assert first.read_text(encoding="utf-8") == "a"
    with pytest.raises(ValueError):
        save_to_vault(tmp_path, "x", "t", folder="../outside")
    assert slugify("!!!") == "sprint-plan"


def test_history_summary_and_check_constraints(tmp_path):
    h = HistoryStore(tmp_path / "h.db")
    a = h.add("team", "q", "r", 4, 100, 2.0, "approved")
    h.add("ask", "q2", "r2", 2, 50, 1.0)
    h.rate(a, 1)
    s = h.summary()
    assert s["runs"] == 2 and s["avg_calls"] == 3 and s["positive_share"] == 1
    with pytest.raises(Exception):
        h.add("other", "q", "r", 1, 1, 1.0)


def test_sus_score():
    assert sus_score([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]) == 100
    assert sus_score([3] * 10) == 50
    with pytest.raises(ValueError):
        sus_score([6] * 10)
