1. Clarifications & Assumptions

1.1 Missing data / assumptions
- No production traffic logs provided; assume traffic of 100-1000 rps peak for capacity planning.
- No database schema versioning; choose small SQLite for prototype; production: PostgreSQL with partitioning.
- No authentication details; assume service is internal with mTLS and API gateway.
- Payment gateway: external third-party with transient and permanent failures.
- Legacy system supports appointments with payment; assume eventual consistency acceptable.

Collection checklist
- Codebase: full source of legacy (endpoints, models)
- Logs: request/response traces, error counts, p50/p95 latencies
- Traffic: request patterns, burstiness, invalid payload rates
- DB snapshots: sample rows at time of failure, indices
- Monitoring: current dashboards and alerts
- Test commands and run history

2. Background reconstruction
- Legacy system: monolith handling scheduling and charging synchronously; single DB.
- Core flow: client -> schedule -> reserve calendar -> charge -> persist -> notify
- Boundaries: payment gateway, calendar API, DB handle persistence
- Dependencies: synchronous calls, no outbox; no idempotency, little retry, no circuit breaker
- Uncertainties: compensation on partial failure is manual; no reconciliation automation

3. Current-state scan & root-cause (see table at root)
- Functionality: duplicate appointments when retries occur — likely missing idempotency
- Performance: long tail latency when payment gateway slows — synchronous blocking
- Reliability: cascading failures due to lack of circuit breaker and retries
- Security: potential leak of sensitive payment details in logs
- Maintainability: monolith codebase — high coupling, no clear boundaries
- Cost: synchronous blocking increases instance footprint and latency cost

4. Greenfield design
- Microservices: Appointment API, Payments Adapter, Calendar Adapter, Event Dispatcher
- Patterns: idempotency keys, transactional outbox, saga compensation for long-running operations
- Circuit breaker on external calls, retry with exponential backoff and jitter
- Unified state machine: statuses (NEW -> RESERVED -> PAID -> CONFIRMED) with explicit compensation steps

Architecture diagram (ASCII):

Client -> API Gateway -> Appointment Service -> Calendar Adapter -> Calendar
                                         |-> Payments Adapter -> Payment Gateway
                                         |-> Outbox -> Event Dispatcher -> Notifications

Key interfaces
- POST /v2/appointments {customer, timeslot, amount, idempotency_key}
- Response {appointment_id, status}
- Field constraints: customer:string <= 128, timeslot: ISO8601, amount: positive int, idempotency_key: <=64

5. Migration & rollout
- Shadow traffic + dual-write read-only for legacy data
- Backfill historical appointments with idempotency mapping
- Canary deployment with 1% traffic, increase to 100% when metrics pass
- Rollback: stop new service; rely on legacy for new writes until fixed

6. Testing & acceptance (see TESTS.md)
- Integration tests for idempotency, retries, circuit breaker, saga and reconciliation

