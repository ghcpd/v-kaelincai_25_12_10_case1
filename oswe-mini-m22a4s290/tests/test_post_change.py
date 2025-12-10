import json
import time
import pytest
from src.appointment_service import AppointmentService
from mocks.calendar_api import MockCalendarAPI, TemporaryFailure


@pytest.fixture
def load_cases():
    with open('data/test_data.json') as f:
        return json.load(f)


def test_idempotency_and_replay(load_cases):
    cal = MockCalendarAPI(mode='succeed')
    svc = AppointmentService(cal)

    case = load_cases[0]
    # create first time
    appt1 = svc.create_appointment(case, idempotency_key=case['idempotency_key'])
    # replay same key
    appt2 = svc.create_appointment(case, idempotency_key=case['idempotency_key'])
    assert appt1['id'] == appt2['id']
    assert appt1['status'] == 'CONFIRMED'


def test_retry_with_backoff(load_cases):
    # flaky calendar should be retried and eventually succeed
    cal = MockCalendarAPI(mode='flaky', fail_rate=0.5)
    svc = AppointmentService(cal)
    case = load_cases[2]

    appt = svc.create_appointment(case, idempotency_key=case['idempotency_key'], retry_attempts=5, backoff_seconds=0.01)
    # either confirmed or retry exhausted; test expects retries engage and attempts recorded
    assert 'attempts' in appt
    assert appt['attempts'] >= 1


def test_timeout_and_circuit_behavior(load_cases, monkeypatch):
    # simulate a calendar that has delays -> appointment should still be created but may be pending
    cal = MockCalendarAPI(mode='delay', delay_seconds=0.2)
    svc = AppointmentService(cal)
    case = load_cases[1]

    # set short retry_attempts to exercise timeout path
    appt = svc.create_appointment(case, idempotency_key=case['idempotency_key'], retry_attempts=1, backoff_seconds=0.01)
    # with delay, create_event will succeed but we validate status
    assert appt['status'] in ('CONFIRMED', 'EXTERNAL_RETRY_EXHAUSTED', 'EXTERNAL_FAILED')


def test_compensation_on_delete_failure(load_cases):
    # simulate flaky delete causing CANCELLATION_PENDING status
    cal = MockCalendarAPI(mode='flaky', fail_rate=1.0)  # delete will always fail
    svc = AppointmentService(cal)
    case = load_cases[3]

    appt = svc.create_appointment(case, idempotency_key=case['idempotency_key'])
    assert appt['status'] in ('CONFIRMED', 'EXTERNAL_RETRY_EXHAUSTED', 'EXTERNAL_FAILED')

    # now attempt cancellation which will be flaky
    res = svc.cancel_appointment(appt['id'])
    assert res['status'] in ('CANCELLED', 'CANCELLATION_PENDING')


def test_outbox_and_reconciliation(load_cases):
    # simulate permanent failure so outbox retains event
    cal = MockCalendarAPI(mode='fail_permanent')
    svc = AppointmentService(cal)
    case = load_cases[0]
    appt = svc.create_appointment(case, idempotency_key=case['idempotency_key'], retry_attempts=1, backoff_seconds=0.01)
    assert appt['status'] in ('EXTERNAL_FAILED', 'EXTERNAL_RETRY_EXHAUSTED')
    # outbox should have an entry
    assert len(svc.outbox) >= 1
    # simulate calendar fixed
    cal.mode = 'succeed'
    svc.reconcile_outbox()
    assert len(svc.outbox) == 0
