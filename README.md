# lab04-workbench — ЛР 4, варіант 8 «Робоче місце Scrum Master»

Етап ЖЦ ПЗ: **1 Планування**. Користувач: Scrum Master. Артефакт: **план спринту .md і .csv**. Додаткова функція: **діаграма завантаження команди**.
Складові: база знань ЛР 2 (`kb/`, сховище kb-vault, індекс Chroma) + мультиагентна система ЛР 3 (`app/`, граф планування спринту) з новим вузлом `retrieve_context` між `intake` і `estimator`.

| Сценарій | Що робить користувач | Метод сервісу |
|---|---|---|
| UC1 Дізнатися правило команди | питання в чаті, відкриває нотатку за посиланням obsidian:// | `ask` |
| UC2 Спланувати спринт | вводить місткість і беклог, бачить хід роботи агентів | `run_team` |
| UC3 Передати план команді | завантажує план .md і .csv, дивиться діаграму завантаження | `TeamRun.report`, `plan_csv`, `load` |
| UC4 Зберегти погоджений план | ім'я + підтвердження → нотатка в `Inbox/` | `save_plan` |
| UC5 Оцінити й стежити за якістю | 👍/👎, історія, середні метрики, CSV | `rate`, `history` |

## Запуск
```bash
cd ~/ai-agents/lab04-workbench && git init && git add -A && git commit -m "Lab 04: skeleton"
cp .env.example .env && nano .env      # ключ, OBSIDIAN_VAULT, CHROMA_PATH (індекс з ЛР 2)
uv sync
uv run pytest -q                       # 16 тестів без API
PYTHONPATH=. uv run streamlit run tests/demo_app.py   # демо без ключа
bash run_lab4.sh                       # 10 справжніх запусків + results/runs.csv
uv run streamlit run streamlit_app.py  # робочий режим, знімки екрана трьох вкладок
```
`docs/` — знімки демонстраційного режиму.

## Фінальний коміт
```bash
git status   # без .env і workbench.db
git add -A && git commit -m "Lab 04: workbench for MAS and knowledge base"
```
