"""Демонстраційний режим запускається без ключа і проходить сценарій UC2."""

from streamlit.testing.v1 import AppTest


def test_demo_mode_runs_team_without_api():
    at = AppTest.from_file("demo_app.py", default_timeout=90).run()
    assert not at.exception
    at.text_area[0].input("Команда: Олена, Ігор.\n- US-1 вхід\n- US-2 картки\n- US-3 нагадування\n- US-4 тема")
    at.button[0].click().run()
    assert any("План спринту" in md.value for md in at.markdown)
