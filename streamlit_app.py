"""Робоче місце Scrum Master: база знань + команда агентів планування спринту.

Запуск: uv run streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st

from workbench.service import WorkbenchService, build_service

MAX_TEAM_RUNS = 10  # захист квоти: запусків команди за сесію
NODE_LABELS = {
    "intake": "Перевірка беклогу і місткості", "retrieve_context": "Пошук правил у базі знань",
    "estimator": "Оцінювач ставить story points", "estimate_check": "Перевірка оцінок",
    "capacity_planner": "Планувальник формує спринт", "risk_analyst": "Аналітик ризиків",
    "capacity_check": "Перевірка суми SP ≤ місткість", "analysis": "Збирання плану і ризиків",
    "scrum_master": "Scrum Master перевіряє план", "gate": "Рішення",
    "publish": "Формування плану", "reject": "Запит відхилено",
}
EXAMPLE = ("Команда: Олена (бекенд), Ігор (мобільний), Марта (QA).\n"
           "- US-1 (високий) Реєстрація і вхід за email\n"
           "- US-2 (високий) Колода карток слів з перекладом\n"
           "- US-3 (середній) Індекс для пошуку слів за підрядком\n"
           "- US-4 (низький) Темна тема інтерфейсу")

st.set_page_config(page_title="Робоче місце Scrum Master", page_icon="🗓️", layout="wide")


@st.cache_resource
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService | None:
    if "service" in st.session_state:  # тести підставляють свій сервіс
        return st.session_state["service"]
    try:
        return cached_service()
    except Exception as exc:  # немає ключа, індексу чи сховища
        st.error(f"Не вдалося запустити сервіс: {exc}")
        st.info("Перевірте .env (GEMINI_API_KEY, OBSIDIAN_VAULT, CHROMA_PATH) "
                "і виконайте індексацію в проєкті ЛР 2: uv run python -m kb.indexer")
        return None


service = get_service()
if service is None:
    st.stop()

state = st.session_state
state.setdefault("messages", [])
state.setdefault("team_runs", 0)

tab_ask, tab_team, tab_history = st.tabs(
    ["Питання до бази знань", "Планування спринту", "Історія і метрики"])

# ---------------------------------------------------------------- UC1: база знань
with tab_ask:
    for message in state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    question = st.chat_input("Запитайте про правила команди щодо бази даних")
    if question:
        state.messages.append({"role": "user", "content": question})
        with st.status("Агент шукає в базі знань…", expanded=False) as status:
            def log(event: dict) -> None:
                if event["author"] != "user" and event["text"]:
                    status.write(f"{event['author']}: {event['text'][:80]}")
            answer = service.ask(question, on_event=log)
            status.update(label="Відповідь готова", state="complete")
        sources = "\n".join(f"- [{s['label']}]({s['url']})" for s in answer.sources)
        content = answer.linked_text + (
            f"\n\n**Фрагменти, знайдені агентом:**\n{sources}" if sources else "")
        if answer.invalid_citations:
            content += ("\n\n:warning: Посилання без підтвердження: "
                        + ", ".join(answer.invalid_citations))
        state.messages.append({"role": "assistant", "content": content})
        st.rerun()

# ---------------------------------------------------------------- UC2-UC4: команда агентів
with tab_team:
    with st.form("team_form"):
        capacity = st.number_input("Місткість команди, story points", min_value=1,
                                   max_value=200, value=20, step=1)
        backlog = st.text_area("Команда і беклог (одна історія в рядку: - US-1 (пріоритет) опис)",
                               height=160, placeholder=EXAMPLE)
        submitted = st.form_submit_button("Запустити планування",
                                          disabled=state.team_runs >= MAX_TEAM_RUNS)
    if submitted and backlog.strip():
        state.team_runs += 1
        request = f"Місткість команди: {int(capacity)} story points.\n{backlog.strip()}"
        with st.status("Команда працює…", expanded=True) as status:
            def show(event: dict) -> None:
                base = event["node"].split("@")[0]
                if base in NODE_LABELS:
                    route = f" → {event['route']}" if event["route"] else ""
                    status.write(f"{NODE_LABELS[base]}{route}")
            state.last_run = service.run_team(request, on_event=show)
            status.update(label="Готово", state="complete", expanded=False)

    run = state.get("last_run")
    if run:
        cols = st.columns(4)
        cols[0].metric("Планів", run.state.get("plans", "—"))
        cols[1].metric("Викликів LLM", sum(run.result.llm_calls.values()))
        cols[2].metric("Токенів", run.result.tokens)
        cols[3].metric("Час, с", run.result.seconds)
        st.markdown(run.report)

        if run.load:  # додаткова функція варіанта: діаграма завантаження команди
            st.subheader("Завантаження команди")
            cap = run.state.get("capacity") or 0
            fair = round(cap / max(len(run.load), 1), 1)
            frame = pd.DataFrame({"Виконавець": list(run.load),
                                  "Story points": list(run.load.values())}).set_index("Виконавець")
            st.bar_chart(frame, horizontal=True)
            st.caption(f"Рівномірна частка місткості на виконавця: {fair} SP; "
                       f"разом заплановано {sum(run.load.values())} з {cap} SP.")

        c1, c2 = st.columns(2)
        c1.download_button("Завантажити план .md", run.report, file_name="sprint_plan.md")
        if run.plan_csv:
            c2.download_button("Завантажити план .csv", run.plan_csv, file_name="sprint_plan.csv")
        st.subheader("Перевірка людиною")
        reviewer = st.text_input("Ваше ім'я")
        confirmed = st.checkbox("Я перевірив оцінки, план і ризики")
        if st.button("Зберегти в Obsidian (Inbox)", disabled=not (confirmed and reviewer.strip())):
            path = service.save_plan(run, reviewer)
            st.success(f"Збережено: {path.name}. Переіндексуйте базу знань.")
        rating = st.feedback("thumbs", key=f"rate_{run.run_id}")
        if rating is not None:
            service.rate(run.run_id, positive=bool(rating))

# ---------------------------------------------------------------- UC5: історія
with tab_history:
    summary = service.history.summary()
    cols = st.columns(4)
    cols[0].metric("Запусків", summary["runs"] or 0)
    cols[1].metric("Сер. викликів LLM", round(summary["avg_calls"] or 0, 1))
    cols[2].metric("Сер. час, с", round(summary["avg_seconds"] or 0, 1))
    share = summary["positive_share"]
    cols[3].metric("Позитивних оцінок", "—" if share is None else f"{share:.0%}")
    rows = service.history.list()
    if rows:
        frame = pd.DataFrame(rows)
        st.dataframe(frame, hide_index=True)
        st.download_button("Експорт CSV", frame.to_csv(index=False), file_name="runs.csv")
    else:
        st.caption("Запусків ще немає.")

# Бічну панель малюємо останньою, щоб лічильник уже враховував поточний запуск
with st.sidebar:
    st.header("Робоче місце Scrum Master")
    st.caption("Етап ЖЦ ПЗ: 1 Планування")
    st.metric("Запусків команди в сесії", f"{state.team_runs} / {MAX_TEAM_RUNS}")
    st.caption(f"Сховище Obsidian: {service.vault_name or 'не налаштовано'}")
