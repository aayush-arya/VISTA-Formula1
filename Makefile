.PHONY: setup data baseline uncertainty test lint
setup:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && pip install -e .
data:
	python scripts/fetch_laps.py --config configs/races.yaml
baseline:
	python scripts/run_tyre_baseline.py
uncertainty:
	python scripts/run_tyre_uncertainty.py
test:
	pytest -q
lint:
	ruff check .
