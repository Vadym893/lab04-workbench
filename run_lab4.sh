#!/usr/bin/env bash
# Справжні запуски ЛР 4. Запуск з кореня lab04-workbench (WSL):  bash run_lab4.sh
# Перед запуском: .env заповнено (ключ, OBSIDIAN_VAULT, CHROMA_PATH з індексом ЛР 2).
set -u
cd "$(dirname "$0")"
mkdir -p results
echo "== 1. Тести (без API)" | tee results/01_pytest.txt
uv run pytest -v 2>&1 | tee -a results/01_pytest.txt
echo "== 2. 10 справжніх запусків (5 планувань + 5 питань)" | tee results/02_real_runs.txt
uv run python -m scripts.real_runs 2>&1 | tee -a results/02_real_runs.txt
git status 2>&1 | tee results/03_git_status.txt
echo -e "\nГотово. Далі: uv run streamlit run streamlit_app.py — знімки екрана трьох вкладок; надішліть папку results/."
