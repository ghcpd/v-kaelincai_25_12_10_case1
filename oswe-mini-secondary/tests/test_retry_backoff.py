from src.appointment_service import AppointmentService, InMemoryStore
from src.outbox_worker import OutboxWorker
from mocks import calendar_mock


def test_retry_then_success():
    # Calendar fails first attempt then succeeds
    calendar_mock.reset(fail_for_n=1)
    store = InMemoryStore()
    service = AppointmentService(store, retries=3)
    worker = OutboxWorker(store, max_retries=3, backoff_base=0.001)

    r = service.create_appointment("user-1", "2025-12-11T08:00:00Z", "2025-12-11T08:30:00Z", idempotency_key="r1")
    appt_id = r['appointment_id']

    # Process outbox until empty or status indicates final
    while store.outbox:
        worker.run_once()

    appt = service.get_appointment(appt_id)
    assert appt.status in ("CONFIRMED", "NOTIFIED")
    assert calendar_mock.calls_count(appt_id) >= 2
