Project: appointment_v2 - Greenfield replacement prototype for legacy appointment system

Quick start:

1) Create venv and install deps
   python -m venv .venv
   .\.venv\Scripts\activate (Windows) OR source .venv/bin/activate (Linux/macOS)
   pip install -r requirements.txt

2) Run tests:
   bash run_tests.sh  OR run_all.sh

Structure:
- src/: service runtime + DB
- mocks/: external dependencies (calendar, payment)
- tests/: pytest integration tests
- data/: test_data.json
- logs/: test logs
- results/: aggregated results and timings

Design summary: see DESIGN.md for analysis, architecture, migration and test plan
