# oswe-mini-secondary — Appointment Scheduling Prototype

This repository contains a greenfield replacement prototype for an appointment scheduling service. It includes an in-memory appointment runtime, transactional outbox worker, deterministic mocks (calendar & notification), and integration tests that exercise idempotency, retry/backoff, Sagas/compensation, and observability assertions.

Quick start

Windows PowerShell

```powershell
# create and activate venv (optional)
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
./run_tests.sh
```

Project structure (key files)

- src/: small runtime + outbox worker
- mocks/: calendar & notification mocks (configurable failure modes)
- tests/: 5 integration tests derived from the design doc
- run_tests.sh: runs pytest and stores artifacts under results/
