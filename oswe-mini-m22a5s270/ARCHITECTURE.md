1. Scope & Assumptions

- Role: Senior architecture and delivery engineer. Deliver a greenfield replacement (not in-place refactor).
- Target: appointment-like legacy service "issue_project" (source available in workspace). Work artifacts created under this repo.
- Assumptions & Missing Data (see checklist):
  1. Missing production traffic patterns (RPS, peak window). Assumption: low to moderate (<100 RPS) typical for demos.
  2. Missing DB snapshots and schema; assume simple relational store for appointments.
  3. Missing auth/ACL details; assume standard bearer token / mutual TLS where required.
  4. Missing SLAs; propose SLOs in section 3.5.


2. Collection Checklist (recommended data to collect before full design)

- Code: full repository, build steps, integration points.
- Logs: rolling logs (last 90 days), sample error traces, request IDs.
- Traffic: RPS, p95/p99 latencies, spikes, error rates by endpoint.
- DB: snapshot, schema, size, retention policy.
- External dependencies: list of downstream APIs & SLAs.
- Monitoring: existing metrics, alerting rules, dashboards.
- Runbooks: failure modes & manual recovery steps.


3. Background Reconstruction (inferred from assets)

- Core Flow: client -> appointments service -> downstream scheduler (/api/v2/schedule).
- Primary boundary: external downstream scheduler (mocked in tests), internal appointment storage and eventing.
- Likely features: create appointment, track state (pending/scheduled/failed), reconciliation/outbox.
- Uncertainties: whether appointments are transactional with calendar provider, whether multi-step compensation exists.


4. Current-State Scan & Root-Cause Analysis

Table: Category | Symptom | Likely Root Cause | Evidence / Needed Evidence

| Category | Symptom | Likely Root Cause | Evidence / Needed Evidence |
|---|---:|---|---|
| Functionality | Pending responses (202) not handled | No polling or eventual status reconciliation | Logs showing 202 without follow-up; missing background poller
| Performance | Timeouts on slow downstreams | Single short timeout + no retry/backoff | Request logs + p95 latency spikes
| Reliability | Transient failures lead to lost appointments | No outbox or durable retry mechanism | Missing outbox records; stack traces showing raised exceptions
| Security | Missing request IDs, unclear masking | Lack of structured logging and masking | Sample logs; audit trails
| Maintainability | Monolithic code with few tests | No modular separation or integration tests | Repo code scan; few tests
| Cost | Unoptimized retries or synchronous blocking | Excessive sync retries causing thread blocking | Metrics and infra costs

For a high-priority issue (lost appointments): hypothesis chain & validation

- Hypothesis: Transient downstream failures are propagated to the caller and cause appointment loss.
- Validation: Verify logs for exceptions during downstream call and check DB/outbox for missing records.
- Fix path: Implement transactional outbox and background worker + dead-letter queue; ensure idempotency keys and reconciliation job.


5. New System Design (Greenfield Replacement)

5.1 Design Goals
- Durable: no appointment accepted by caller can be silently lost.
- Observable: structured logs with request/appointment IDs; metrics for retries, success, failures.
- Resilient: retry with backoff, circuit breaker, and outbox/Saga for eventual consistency.
- Testable: automated integration tests for crash points.

5.2 Capability Boundaries & Service Decomposition

- API Gateway / Frontend: Auth, validation, routing.
- Appointment API Service (owner of business logic): receives CreateAppointment requests, validates, writes canonical record, enqueues outbox event.
- Outbox Worker: reads outbox, calls downstream scheduler with idempotency keys, retries with backoff, publishes results to event store; moves failed messages to DLQ.
- Audit / Reconciliation Service: periodic scan to detect differences and repair state.
- Downstream Adapter: thin adapter for scheduling API; implements circuit breaker/timeouts.

5.3 Unified State Machine

- States: INIT -> ACCEPTED -> SCHEDULED | PENDING -> COMPLETED | FAILED -> RETRYING -> DLQ
- Transitions driven by events from Outbox Worker and reconciliation.

5.4 Idempotency, Retries, Circuit Breaker, Compensation

- Idempotency: require client-provided idempotency-key; fallback to generated key; store keys keyed by appointment ID.
- Retries: exponential backoff with capped retries and jitter. Keep retry count & next attempt timestamp in outbox.
- Circuit Breaker: open on high error rate for downstream; short-circuit new calls and enqueue for later.
- Compensation: Saga pattern for multi-step operations; for single step external scheduler, use transactional outbox + DLQ.

5.5 Architecture Diagram (ASCII)

Client -> API Gateway -> Appointment Service -> (DB + Outbox)
                                    |
                                    v
                              Outbox Worker -> Downstream Adapter -> Scheduler
                                    |
                                    v
                                   DLQ / Reconciliation

5.6 Key Interfaces & Example Schema

API POST /appointments
Request JSON example:
{
  "id": "uuid",
  "time": "2025-12-11T09:00:00Z",
  "patient": "Alice",
  "idempotency_key": "client-supplied-key"
}
Field constraints:
- id: UUID string, required
- time: ISO-8601 timestamp, required
- patient: string <= 256 characters
- idempotency_key: optional string <= 128 characters

Downstream adapter request schema mirrors appointment payload. Responses: 200 (scheduled), 202 (accepted/pending), 4xx/5xx.

5.7 Migration & Parallel Run Strategy

Options:
- Shadow traffic: dual-write new service and legacy system for read comparisons.
- Read-only backfill for historical data into new DB and reconcile.
- Phased cutover: canary small percentage -> increase on successful metrics.

Rollback: keep legacy service running behind a feature flag; can route traffic back on rollback criteria.


6. Testing & Acceptance

6.1 Repeatable Integration Tests (derived from crash points): table

| # | Target Issue | Preconditions/Data | Steps | Expected outcome | Observability assertions |
|---:|---|---|---|---|---|
| 1 | Healthy path | immediate type | Post appointment | 200 and scheduled | logs contain request_id, success metric increments |
| 2 | Timeout + retry | delayed type, low timeout | Post appointment | either retry then success or outbox entry | retry metric >0, logs show retries |
| 3 | Pending (202) | pending type | Post appointment | 202 returned; background reconciliation will mark scheduled | outbox has pending record, reconciliation logs |
| 4 | Downstream errors | error type | Post appointment repeatedly | after retries, entry moves to DLQ/outbox | failure metric increments, DLQ contains entry |
| 5 | Idempotency | same idempotency key twice | Post same appointment twice | second returns idempotent response | idempotent_hits metric increments, downstream called once |

6.2 Acceptance Criteria (Given-When-Then + SLOs)

- Given an appointment request with valid fields, when downstream is healthy, then API responds 200 within 500ms p95.
- Given transient failures, when retries occur, then 99% of appointments are eventually scheduled within 60s.
- SLOs: availability 99.9%, p95 latency <500ms (happy path), reconciliation success rate >99% within 5 minutes.


7. Observability & Logging Schema

- Structured JSON logs: {timestamp, level, request_id, appointment_id, event, downstream_status, masked_patient}
- Example: {"timestamp":"...","request_id":"r-123","appointment_id":"case-1","event":"success","downstream_status":200}
- Masking: patient names truncated to first letter + '***'; any PII must be redacted.


8. One-click Test Fixture

- run_all.sh starts mock server, runs pytest, writes logs to logs/, results to results/aggregated_metrics.json and outputs basic pass/fail counts.


9. Next Steps & Data Needs

- Collect: production traffic, DB schema, auth, monitoring dashboards.
- Implement: full service with persistent DB, message broker (e.g., Kafka/Rabbit), robust outbox, circuit breaker library, and reconciliation service.
