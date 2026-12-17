"""Тести інтерфейсу Streamlit без браузера (streamlit.testing.v1.AppTest)."""

from streamlit.testing.v1 import AppTest

from tests.fixtures import REQUEST

BACKLOG = REQUEST.split("\n", 1)[1]  # без рядка місткості: її задає поле форми


def start(service) -> AppTest:
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60)
    at.session_state["service"] = service  # підмінний сервіс замість Gemini
    return at.run()


def test_three_tabs_and_no_errors(service):
    at = start(service)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Питання до бази знань", "Планування спринту",
                                         "Історія і метрики"]


def test_chat_answer_with_sources(service):
    at = start(service)
    at.chat_input[0].set_value("Скільки разів повторюється оплата?").run()
    assistant = [m for m in at.chat_message if m.name == "assistant"]
    text = assistant[-1].markdown[0].value
    assert "](obsidian://open?vault=kb-vault" in text
    assert "Фрагменти, знайдені агентом" in text


def test_team_run_chart_and_human_approval(service):
    at = start(service)
    at.number_input[0].set_value(13)
    at.text_area[0].input(BACKLOG)
    at.button[0].click().run()  # кнопка форми «Запустити планування»
    assert not at.exception
    assert any("Обрані історії" in md.value for md in at.markdown)
    assert any("Завантаження команди" in h.value for h in at.subheader)
    save = next(b for b in at.button if b.label == "Зберегти в Obsidian (Inbox)")
    assert save.disabled  # без підтвердження зберегти не можна
    at.text_input[0].input("Пасечнік")
    at.checkbox[0].check().run()
    next(b for b in at.button if b.label == "Зберегти в Obsidian (Inbox)").click().run()
    assert any("Збережено" in s.value for s in at.success)
    assert list((service.vault / "Inbox").glob("*.md"))


def test_history_tab_shows_runs(service):
    service.run_team(REQUEST)
    at = start(service)
    assert at.metric[0].value == "1" or any(m.label == "Запусків" and m.value == "1" for m in at.metric)


def test_run_limit_disables_button(service):
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60)
    at.session_state["service"] = service
    at.session_state["team_runs"] = 10
    at.run()
    assert at.button[0].disabled


def test_missing_configuration_is_reported(monkeypatch):
    # load_dotenv не перезаписує наявні змінні, тому хибний шлях діє і за наявності .env
    monkeypatch.setenv("OBSIDIAN_VAULT", "/nonexistent/kb-vault")
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60).run()
    assert not at.exception
    assert "Не вдалося запустити сервіс" in at.error[0].value
