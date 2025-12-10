# Compare report — legacy vs greenfield prototype

Summary

| Aspect | Legacy (issue_project) | Greenfield prototype |
|---|---:|---:|
| Tests total | 7 | 5 |
| Passed | 4 | 5 |
| Failed | 3 | 0 |
| Dominant risk | Missing normalization in preprocess | External integration correctness (calendar/notification) addressed via outbox & retries |
| P50 latency | ~0.27s (test session) | 0.02s |

Rolling out guidance

- Start with read-only shadow of greenfield, run the reconciliation job to validate behavior.
- Dual-write only when shadow results are stable and success_rate > 99% for X hours.
- Cut over in stages: regional canary -> 10% traffic -> 50% -> full.

