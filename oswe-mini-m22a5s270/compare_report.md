# Compare Report (pre/post)

This file will contain diffs for correctness, latency p50/p95, errors/retries, and rollout guidance.

## Quick Summary (test-run)

- Integration tests executed: 5
- Passed: 5
- Artifacts written: results/results_post.json, logs/log_post.txt

## Observed test artifacts

- Log excerpt in logs/log_post.txt includes structured request IDs and events (success, failed, idempotent_hit).
- Retry occurrences observed (some tests triggered retries due to tight timeouts).

## Guidance

- The numbers above derive from a small integration test set. For production SLOs capture real traffic p50/p95 and error budgets.

