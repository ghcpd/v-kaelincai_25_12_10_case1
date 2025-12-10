from src.appointment_service import AppointmentService, InMemoryStore
from src.outbox_worker import OutboxWorker
from mocks import calendar_mock


def test_permanent_calendar_failure_triggers_failed_state():
    # Calendar always fails -> appointment should end up FAILED
    calendar_mock.reset(fail_for_n=99)
    store = InMemoryStore()
    service = AppointmentService(store)
    worker = OutboxWorker(store, max_retries=2, backoff_base=0.001)

    r = service.create_appointment("user-1", "2025-12-12T09:00:00Z", "2025-12-12T09:40:00Z", idempotency_key="c1")
    appt_id = r['appointment_id']

    # Process all events until exhausted
    while store.outbox:
        worker.run_once()

    appt = service.get_appointment(appt_id)
    assert appt.status == "FAILED"
    assert calendar_mock.calls_count(appt_id) == 3  # initial + 2 retries
