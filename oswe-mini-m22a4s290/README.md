Greenfield replacement prototype for an Appointment Scheduling service (demo)

How to run
1. (Optional) Create virtualenv
2. pip install -r requirements.txt
3. Run all tests: ./run_all.sh

What this repo contains
- src/appointment_service.py : core runtime with idempotency/outbox and retry/backoff demonstrations
- mocks/calendar_api.py : simulated external calendar with modes to exercise flaky/permanent failures
- data/test_data.json : canonical test cases (5 cases including idempotency replay and cancellation)
- tests/test_post_change.py : integration tests that validate idempotency, retries, timeout behaviors, compensation and outbox reconciliation
- run_tests.sh : runs pytest and deposits a minimal results JSON into results/post_results.json
- compare_report.md : template for correctness & performance diff after rollout

Goal
Demonstrate robust patterns: idempotency keys; retry + backoff; timeout propagation; circuit-breaker style handling (simplified); transactional outbox; Saga-like compensation for cancellations; reconciliation operations.

Limitations
- This is a local prototype. External integrations are mocked.
- For production-grade system, replace MockCalendarAPI with real HTTP client, add persistence (RDB/NoSQL), observability (structured logs/metrics/tracing), and distributed coordination for Sagas/outbox.
