import json
import os

def pytest_sessionfinish(session, exitstatus):
    os.makedirs('results', exist_ok=True)
    summary = {'exitstatus': exitstatus, 'tests': []}
    # minimal: we write exitstatus; detailed per-test data can be added later
    with open('results/results_post.json', 'w') as f:
        json.dump(summary, f, indent=2)
