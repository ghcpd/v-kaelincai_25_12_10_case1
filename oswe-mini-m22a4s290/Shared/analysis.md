1. Executive summary

- Role: Senior architecture & delivery engineer
- Mission: Design greenfield replacement for a legacy appointment-like system; create a runnable prototype demonstrating resilient patterns (idempotency, retry/backoff, compensation, outbox/reconcile)
- Workspace: prototype code in this repo under oswe-mini-m22a4s290


2. Clarifications & Missing Data (3.1)

2.1 What is missing (explicit list we need to collect before production design):
- Full legacy system architecture (components, SSO, proxies)
- Traffic profile: QPS, peak concurrency, latency SLOs
- Database schema(s) & size, retention policy
- Current error rates, production logs & traces
- External dependencies (calendar vendors, payment gateways, auth providers)
- Operational constraints: maintenance windows, deployment pipeline, DR/backup
- Compliance & data residency rules (PII, HIPAA, GDPR?)
- Existing observability (metrics names, dashboards, alerting rules)
- Existing user flows (edge cases: recurring appointments, reschedules, reminders)

2.2 Assumptions (if missing data not available):
- Traffic: 100 rps normal, 300 rps peak
- Appointments are small JSON objects stored in a relational DB; consistency matters for user-facing state
- External calendar has occasional transient failures
- We must ensure no duplicate appointments (idempotency)
- Greenfield replacement must be backward-compatible at API-level

2.3 Data collection checklist (deliverable to operations or SRE before full migration):
- Code: current repo, deployments, infra-as-code, config
- Logs: last 30 days at INFO & ERROR levels
- Traces: distributed traces for top 10 slow routes
- DB snapshots: schema + data sample (anonymized)
- Traffic traces: top N endpoints, QPS histograms, p50/p95 latency
- Error & retry data: counts and stack traces
- Secrets & keys inventory
- Runbooks for common incidents


3. Background Reconstruction (3.2)

Note: The visible asset in the workspace is a toy MNIST classifier demonstrating a regression bug; no appointment runtime was found. For this analysis, we map the observed patterns (regression, missing validation, inadequate tests) into an appointment scheduling domain.

Inferred legacy business context (hypothesis):
- Purpose: Customers create, update, cancel appointments; system writes to an internal DB and calls external calendar providers (Google/Outlook)
- Core flows:
  - Create appointment: client -> API -> validate -> write DB -> call external calendar -> confirm -> return
  - Cancel appointment: client -> API -> update DB -> call external calendar to delete -> confirm
  - Reconcile: periodic job to re-send events left in an outbox
- Boundaries/dependencies:
  - Auth service for user identity (not present in repo)
  - External calendar (3rd-party) with transient failures
  - Persistence (RDB for canonical state; message queue or outbox table for external events)

Uncertainties:
- Whether appointments have strong transactional requirements across external calendar provider
- Existence of long-running flows (recurring appointments or reschedules)
- Whether notifications/email reminders exist


4. Current-State Scan & Root-Cause Analysis (3.3)

Because there was no appointment code in the visible repo, we analyze common failure classes and map to evidence you should collect.

Table: Category | Symptom | Likely Root Cause | Evidence / Needed Evidence

1) Functionality | Duplicated appointments on retry | Missing idempotency keys or not persisted | API logs: repeated create calls with same client key; db rows duplicates
2) Performance | Spikes in latency for create endpoint | Blocking synchronous external call in request thread; no timeout | Traces showing create endpoint waiting on external calendar; thread pool saturation
3) Reliability | Appointment created locally but never scheduled externally (event loss) | No transactional outbox; direct write-then-call sequence with no retry on failure | DB has PENDING_EXTERNAL rows; external API shows missing events; no outbox records
4) Security | Sensitive data logged (PII) | Unstructured logging of full payloads | Log samples contain names/emails/phone in plaintext
5) Maintainability | Regression bugs from refactor cause behavioral changes (example: MNIST normalization bug) | Lacking unit/integration tests, missing schema validation | Test coverage reports, recent PRs showing changes to preprocessing functions
6) Cost | Excessive retries causing higher 3rd-party API costs | No circuit breaker threshold, immediate retry loops | Billing records; logs show repeated external calls for same request

High-priority issues & hypotheses with validation methods
- Hypothesis A: No idempotency: repeated client retries create duplicate appointments.
  - Validation: find logs with repeated create operations; run a replay test with the same idempotency key and count DB rows.
  - Fix path: Add idempotency key contract; persist idempotency mapping; ensure create operation returns existing resource when replays detected.
- Hypothesis B: Outbox missing leading to lost external events on transient errors.
  - Validation: Correlate DB writes with external calendar events; look for records marked as PENDING_EXTERNAL and absent in calendar.
  - Fix path: Implement transactional outbox: append event to outbox within same DB transaction; separate reconciler reads outbox, posts to external system with retry/backoff; mark outbox entry complete.
- Hypothesis C: No safe retry/backoff and no circuit breaker
  - Validation: traces and logs where the external system has slow responses causing upstream timeouts.
  - Fix path: Add exponential backoff with jitter, cap retry attempts; implement circuit breaker with threshold + cooldown; surface metrics for circuit state.


5. New System Design (Greenfield) (3.4)

Target state and principles
- Capability boundaries: API Gateway (public endpoints), Appointment Service (API + domain logic), Persistence (RDB), Outbox & Reconciler, External Adapter service (calendar connector), Observability ingest (metrics+tracing), Auth/Identity
- Design goals: correctness (no duplicates), resiliency (retry/backoff, circuit breaker), auditability (structured logs and reconciliation), operational simplicity (clear runbooks)

Service Decomposition (high level)
- api-gateway: validates JWT, rate-limits, forwards to appointment-service
- appointment-service: core domain; accepts requests; uses idempotency keys; persists canonical state; writes outbox
- outbox-reconciler: reads outbox table and applies to external adapter
- external-adapter: encapsulates calendar API specifics; provides idempotency and error semantics for calendar provider
- audit-service: stores immutable audit events (append-only)

Unified state machine (appointments)
- States: CREATED (local write) -> OUTBOX_ENQUEUED -> EXTERNAL_SENT -> CONFIRMED | EXTERNAL_FAILED -> RETRYING -> CONFIRMED or EXTERNAL_RETRY_EXHAUSTED
- Cancellation: CANCEL_REQUESTED -> CANCELLATION_OUTBOX -> EXTERNAL_CANCELLED -> CANCELLED
- Compensation: Saga steps when external cancellation fails, mark CANCELATION_PENDING and alert

Idempotency, Retries, Circuit-breaker
- Idempotency: Accept idempotency-key header; persist mapping (idempotency_key -> appointment_id) in a strongly consistent DB; ensure create is idempotent.
- Retry + backoff: Outbox reconciler and external adapter use exponential backoff with full jitter; retry attempts configurable and capped.
- Timeouts: All calls to external systems must have deadline shorter than API request timeout to avoid resource blocking.
- Circuit breaker: If external provider fails >N times in window, short-circuit and mark events for deferred processing and raise alerts.
- Compensation/Saga: For cross-service operations (e.g., payment + calendar), use Saga orchestration with compensating actions. For calendar only, outbox + reconcile suffices.

Architecture (ASCII)

Client -> API-Gateway -> Appointment-Service -> (DB)
                                 |                    |
                                 |                    -> Outbox table -> Outbox-Reconciler -> External-Adapter -> External Calendar
                                 -> Audit/Events -> (Audit store)


Key interfaces / API schemas (JSON) with constraints

1) POST /appointments
Request body schema:
{
  "title": "string (1..255)",
  "start": "ISO8601 datetime",
  "end": "ISO8601 datetime (end > start)",
  "attendees": ["email"...],
  "metadata": {"optional": "json"}
}

Headers:
- Idempotency-Key: string <= 64 characters (optional but strongly recommended)

Response:
{
  "id": "uuid",
  "status": "CREATED|CONFIRMED|PENDING_EXTERNAL",
  "created_at": "ISO8601",
  "links": {"self": "/appointments/{id}"}
}

Field-level validation
- title: required, non-empty, max 255 chars
- start/end: validated datetimes; timezone-normalized
- attendees: validate email regex; max 50

Observability & structured logging
- Each request must carry a unique request_id (UUID) and idempotency_key where present.
- Log fields (JSON): timestamp, request_id, idempotency_key (masked if sensitive), user_id (if present), operation, component, level, message, error (stack/safe message)

Masking rules: always mask personal identifiers: e.g., email -> x***@domain

Example structured log (JSON):
{
  "timestamp": "2025-12-10T12:00:00Z",
  "request_id": "req-...",
  "idempotency_key": "key-xxxx",
  "user_id": "user-123",
  "operation": "create_appointment",
  "component": "appointment-service",
  "level": "INFO",
  "message": "Appointment created and outbox enqueued",
  "appointment_id": "appt-..."
}


6. Migration & Parallel run (3.4 continued)

Recommended plan
- Phase 0: Feature parity tests + shadow traffic (read-only verification). Run new service in parallel against production reads.
- Phase 1: Shadow write (duplicate writes to new system) — do not let new system affect production state; record divergences.
- Phase 2: Dual-write with careful reconciliation: writes go to old system as primary and new system as secondary (or vice versa). Maintain short TTL for divergence detection and automatic reconciliation tasks.
- Phase 3: Canary traffic: Route small percent of reads & writes to new system with monitoring on correctness and latency. Increase gradually.
- Phase 4: Cutover: when metrics meet SLA, switch active traffic to new system with a rollback plan to resume previous system in <N minutes.

Backfill & Rollback
- Backfill: export canonical appointment rows from legacy DB; run one-time migration to new DB with import process idempotent (idempotency keys for import batches); keep reconciliation mode on during backfill.
- Rollback: Feature flag gating the new system; retain ability to switch read/write to legacy system and run reconciliation on missed items.


7. Testing & Acceptance (Dynamic tests) (3.5)

Derive 6 repeatable integration tests from high-risk areas. Each test here maps to tests/test_post_change.py in the prototype.

Test 1: Idempotency replay
- Target issue: Duplicate appointments when client retries
- Preconditions: service running, Mock calendar succeed
- Steps: Create appointment with idempotency_key=K; re-send same create with same K
- Expected outcome: Single appointment exists; both responses report same appointment_id
- Observability: logs show idempotency_key usage; metric `appointments.created` increments only once

Test 2: Retry with backoff
- Target issue: transient external failures
- Preconditions: calendar set to flaky with fail_rate 0.5
- Steps: Create appointment with retry_attempts=5
- Expected outcome: Either appointment is confirmed (after some retries) or outbox contains event for reconciliation
- Observability: metrics for `external.api.retries`, logs for retry attempts

Test 3: Timeout propagation / circuit breaker
- Target issue: External slowness blocks request thread
- Preconditions: calendar responds slowly (mode=delay)
- Steps: Create appointment with limited retry attempts and short timeout
- Expected outcome: API quickly returns with result status PENDING or EXTERNAL_RETRY_EXHAUSTED rather than hanging; circuit opens if repeated
- Observability: traces show short request duration; circuit breaker metrics increment

Test 4: Compensation on delete failure (Saga)
- Target issue: Cancellation is not guaranteed when external delete fails
- Preconditions: create appointment successfully; calendar configured to be flaky in deletion
- Steps: Cancel appointment
- Expected outcome: appointment status becomes CANCELLED or CANCELLATION_PENDING and reconciliation enqueues re-tries
- Observability: audit events indicate cancellation attempt and compensation events

Test 5: Outbox & reconciliation
- Target issue: Lost external events due to permanent early failure
- Preconditions: calendar in fail_permanent for initial run
- Steps: Create appointment (outbox should be filled); switch calendar to succeed; run outbox reconcile
- Expected outcome: outbox drained, appointment status becomes CONFIRMED
- Observability: outbox table metrics; reconciliation success metric

Test 6: Healthy path
- Target issue: Validate p50/p95 latency and success on optimistic path
- Preconditions: calendar succeed
- Steps: Create 50 appointments in parallel
- Expected outcome: p50 and p95 latency under SLO (e.g., p95 < 300ms) and success rate > 99.9%
- Observability: histogram metrics (latency), success rate, retry counts

Acceptance criteria (Given-When-Then + SLOs)
- Given a valid create request with idempotency-key K
  When client retries the identical request within 24 hours
  Then the system returns the same appointment id and does not create duplicates
- SLOs
  - Availability for create endpoint: 99.95% (monthly)
  - P95 end-to-end latency under typical load: <= 300ms
  - Idempotency correctness: 100% (tests must pass)
  - Reconciliation success: 99.9% of outbox events processed within 1 hour


8. Lifecycle mapping (Appointment focus)

- init: client sends create request; validation; write local DB; enqueue outbox; return resource id (CREATED) – crash points: DB write failure, missing idempotency mapping
- in-progress: reconciler picks outbox item; external create attempted – crash points: network timeouts, transient provider errors, retries
- success/failure: success = external provider acknowledged -> CONFIRMED; failure = external provider returns permanent error -> EXTERNAL_FAILED (trigger alert); if transient -> go to RETRYING then CONFIRMED or EXHAUST
- Crash points to mark in logs: exception stack, request_id, idempotency_key, appointment_id

Root-cause evidence to capture on failures
- Sample log lines with request_id and idempotency_key
- External API response codes and body
- DB row snapshots: appointment record and outbox entry

Improvements (explicit)
- Enforce idempotency keys on client side and server side mapping
- Add retry with exponential backoff + jitter and cap attempts
- Implement circuit breaker around external adapter
- Outbox transactional pattern + reconciler for eventual consistency
- Centralized structured logging and tracing with request_id


9. Structured logging schema (short)

Fields: timestamp, severity, request_id, idempotency_key, user_id, correlation_id, component, operation, appointment_id, status, message, error

Masking: mask sensitive fields (names, emails) before logging

10. One-click test fixture

- run_all.sh executes setup.sh then run_tests.sh. run_tests.sh runs pytest and produces results/post_results.json. Tests are deterministic under seed control (note: MockCalendarAPI uses randomness in 'flaky'; to make deterministic in CI seed random module when needed). 

11. Deliverables included in this workspace
- src/appointment_service.py : prototype logic demonstrating idempotency, outbox, retry/backoff, compensation
- mocks/calendar_api.py : mocked external provider with modes
- data/test_data.json: canonical 5 cases
- tests/test_post_change.py: integration test suite exercising crash points
- run_all.sh / setup.sh / run_tests.sh: one-click fixture
- logs/log_post.txt and results/results_post.json: sample artifacts
- Shared/analysis.md (this document) and compare_report.md: rollout guidance and metrics to collect


12. Next steps & recommended artifacts to collect from production
- Gather traffic profiles & error traces
- Sample DB snapshot + outbox table
- Real external provider SLA / billing model
- Existing credentials secrets rotations
- Operational runbooks for incident mitigation


Appendix: Example API JSON samples
- Create request example
{
  "title": "Business Sync",
  "start": "2025-12-17T15:00:00Z",
  "end": "2025-12-17T15:30:00Z",
  "attendees": ["user@example.com"]
}

- Stored appointment record sample
{
  "id": "uuid",
  "title": "Business Sync",
  "start": "2025-12-17T15:00:00Z",
  "end": "2025-12-17T15:30:00Z",
  "status": "CONFIRMED",
  "created_at": "2025-12-10T12:00:00Z",
  "metadata": {}
}


End of analysis.md
