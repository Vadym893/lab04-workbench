"""10+ справжніх запусків робочого місця через сервісний шар і експорт журналу в CSV.

uv run python -m scripts.real_runs   -> results/runs.csv, results/plans/*.md|*.csv
"""

import json
import time
from pathlib import Path

import pandas as pd

from workbench.service import build_service

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = [
    "Скільки разів наш сервіс повторює оплату після помилки серіалізації?",
    "Які запити не приймаються до основної гілки за правилами команди?",
    "Чому індекс не прискорив запит з LIKE і як це виправити?",
    "Який рівень ізоляції транзакцій у PostgreSQL за замовчуванням?",
    "Як працює шардинг у MongoDB?",
]


def main() -> None:
    service = build_service()
    out = ROOT / "results"
    (out / "plans").mkdir(parents=True, exist_ok=True)
    requests = json.loads((ROOT / "eval" / "requests.json").read_text(encoding="utf-8"))
    for item in requests:
        run = service.run_team(item["request"])
        (out / "plans" / f"{item['id']}.md").write_text(run.report, encoding="utf-8")
        (out / "plans" / f"{item['id']}.csv").write_text(run.plan_csv, encoding="utf-8")
        print(f"team {item['id']}: {run.state.get('stop_reason')}, "
              f"calls {sum(run.result.llm_calls.values())}, {run.result.seconds} s, load {run.load}")
        time.sleep(5)
    for q in QUESTIONS:
        answer = service.ask(q)
        print(f"ask: {q}\n  -> {answer.text[:200]}\n  sources: {[s['label'] for s in answer.sources]},"
              f" invalid: {answer.invalid_citations}")
        time.sleep(5)
    pd.DataFrame(service.history.list(limit=1000)).to_csv(out / "runs.csv", index=False)
    print("summary:", service.history.summary())


if __name__ == "__main__":
    main()
