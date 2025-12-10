Project: Appointment System - Greenfield Replacement Scaffold

This repository contains:
- src/: core runtime code (idempotency, retry/outbox, structured logging)
- mocks/: mock API server for downstream dependency
- tests/: pytest integration tests covering crash points/risks
- data/: canonical test cases
- scripts: setup.sh, run_tests.sh, run_all.sh
- results/, logs/: artifacts created by test runs

How to run:
1. Install dependencies: ./setup.sh
2. Run all tests and collect artifacts: ./run_all.sh
3. Inspect logs/log_post.txt and results/results_post.json

Notes:
- The mock server runs on 127.0.0.1:5001 and simulates immediate/delayed/pending/error behaviors
- ARCHITECTURE.md contains the analysis, design, test cases and migration guidance.

