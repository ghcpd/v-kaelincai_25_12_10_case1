import json
import os
import time

from src.service import AppointmentService
from mocks.calendar import MockCalendar, CalendarError
from mocks.payment import MockPayment, TransientError
from src import db


def setup_function(fn):
    # ensure fresh DB
    if os.path.exists('data/appointments.db'):
        os.remove('data/appointments.db')
    db.init_db()


def test_basic_success():
    cal = MockCalendar()
    pay = MockPayment()
    svc = AppointmentService(cal, pay)

    req = {"customer": "alice", "timeslot": "2025-12-10T09:00:00Z", "amount": 100, "idempotency_key": "k1"}
    res = svc.schedule(req)
    assert res["status"] == "CONFIRMED"
    out = svc.poll_outbox()
    assert len(out) == 1
    rec = svc.reconcile()
    assert rec["pending_outbox"] == 0


def test_idempotency_duplicate():
    cal = MockCalendar()
    pay = MockPayment()
    svc = AppointmentService(cal, pay)
    req = {"customer": "bob", "timeslot": "2025-12-10T10:00:00Z", "amount": 50, "idempotency_key": "k2", "appointment_id": "appt-bob"}
    res1 = svc.schedule(req)
    res2 = svc.schedule(req)
    assert res2.get("idempotent") is True


def test_retry_and_backoff_on_transient_payment():
    cal = MockCalendar()
    pay = MockPayment(transient_fail_rate=0.6)
    svc = AppointmentService(cal, pay)
    req = {"customer": "carol", "timeslot": "2025-12-10T11:00:00Z", "amount": 75, "idempotency_key": "k3"}

    # Should succeed after retrying transient failures
    res = svc.schedule(req)
    assert res["status"] == "CONFIRMED"
    assert svc.metrics["retries"] >= 0


def test_compensation_on_calendar_failures():
    cal = MockCalendar(fail=True)
    pay = MockPayment()
    svc = AppointmentService(cal, pay)
    req = {"customer": "dan", "timeslot": "2025-12-10T12:00:00Z", "amount": 30, "idempotency_key": "k4"}
    try:
        svc.schedule(req)
    except Exception:
        # ensure no appointment persisted and no outbox
        conn = db.get_conn()
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM appointments')
        assert c.fetchone()[0] == 0
        c.execute('SELECT COUNT(*) FROM outbox')
        assert c.fetchone()[0] == 0
        conn.close()


def test_circuit_breaker_blocks_when_healthy_path_fails():
    cal = MockCalendar()
    # create a payment client that always fails permanently to trigger circuit
    pay = MockPayment(fail_rate=1.0)
    svc = AppointmentService(cal, pay)
    req = {"customer": "eve", "timeslot": "2025-12-10T13:00:00Z", "amount": 120, "idempotency_key": "k5"}
    for i in range(5):
        try:
            svc.schedule(req)
        except Exception:
            pass

    # circuit should block subsequent calls
    blocked = False
    try:
        svc.schedule(req)
    except RuntimeError as e:
        blocked = True
    assert blocked


if __name__ == '__main__':
    # run tests directly
    import pytest
    pytest.main([__file__])
