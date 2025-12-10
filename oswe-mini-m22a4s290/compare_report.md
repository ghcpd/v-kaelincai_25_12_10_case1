Compare Report Template

Summary
- Pre-change baseline: legacy system behavior
- Post-change: new greenfield system (this repo)

Metrics to collect
- Correctness: percent of successful appointment creations (confirmed in external calendar)
- Idempotency: replay with same idempotency key should create only one appointment
- Retry counts: p50/p95 retry attempts on transient failures
- Latency: p50/p95 end-to-end (including external calls)
- Error rates: permanent failures, reconciliations required

Suggested rollout
1. Shadow traffic: send production writes to new system and legacy in parallel (non-blocking)
2. Compare outcomes and reconcile differences using reconciliation runbooks
3. Run dual writes with quick rollback (feature flags)
4. Cutover read traffic once metrics and correctness aligned

Notes
- Include detailed logs and metrics to pinpoint divergence (request ID, idempotency key, timestamps, external API responses)
