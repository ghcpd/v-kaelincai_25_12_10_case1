"""Deterministic Calendar mock.

Behavior controls are module-level: set `fail_for_n` to cause first N attempts for a given appointment to fail.
The mock stores call counts so tests can assert how many external reservations were attempted.
"""
from typing import Tuple

# Global state used for tests (reset between tests)
_state = {
    "fail_for_n": 0,
    "calls": {},
}


def reset(fail_for_n: int = 0):
    _state['fail_for_n'] = fail_for_n
    _state['calls'] = {}


def reserve(appointment_id: str, attempt: int) -> Tuple[bool, str]:
    calls = _state['calls'].get(appointment_id, 0) + 1
    _state['calls'][appointment_id] = calls

    if calls <= _state['fail_for_n']:
        return False, f"forced-fail-attempt-{calls}"

    # success
    return True, f"reserved-{appointment_id}"


def calls_count(appointment_id: str) -> int:
    return _state['calls'].get(appointment_id, 0)
