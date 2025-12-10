"""Deterministic Notification mock.

Settings:
- fail_for_n: first N attempts fail

"""
from typing import Tuple

_state = {"fail_for_n": 0, "calls": {}}


def reset(fail_for_n: int = 0):
    _state['fail_for_n'] = fail_for_n
    _state['calls'] = {}


def send(appointment_id: str, attempt: int) -> Tuple[bool, str]:
    calls = _state['calls'].get(appointment_id, 0) + 1
    _state['calls'][appointment_id] = calls

    if calls <= _state['fail_for_n']:
        return False, f"notify-fail-{calls}"

    return True, f"notified-{appointment_id}"


def calls_count(appointment_id: str) -> int:
    return _state['calls'].get(appointment_id, 0)
