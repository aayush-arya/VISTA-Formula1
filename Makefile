.PHONY: setup data data-safety-car results baseline uncertainty safety-car eval test lint
setup:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && pip install -e .
data:
	python scripts/fetch_laps.py --config configs/races.yaml
data-safety-car:
	python scripts/fetch_laps.py --config configs/safety_car_races.yaml --out-dir data/processed/safety_car_laps
results:
	python scripts/fetch_results.py
baseline:
	python scripts/run_tyre_baseline.py
uncertainty:
	python scripts/run_tyre_uncertainty.py
safety-car:
	python scripts/count_track_events.py
	python scripts/run_safety_car.py
undercut:
	python scripts/run_undercut.py
strategy-offline:
	python scripts/run_eval.py --config configs/eval_strategy_dev.yaml --include-extra-races --out reports/eval_strategy_offline --run-id strategy-offline
eval:
	python scripts/run_eval.py
test:
	pytest -q
lint:
	ruff check .
