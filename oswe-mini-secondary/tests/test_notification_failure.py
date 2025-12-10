from src.appointment_service import AppointmentService, InMemoryStore
from src.outbox_worker import OutboxWorker
from mocks import calendar_mock, notification_mock


def test_notification_retries_then_mark_failed():
    # Notification fails first 2 attempts then exhausted
    calendar_mock.reset(fail_for_n=0)
    # Make notification fail more times than we allow retries so the worker exhausts attempts
    notification_mock.reset(fail_for_n=3)

    store = InMemoryStore()
    service = AppointmentService(store)
    worker = OutboxWorker(store, max_retries=2, backoff_base=0.001)

    r = service.create_appointment("user-1", "2025-12-14T10:00:00Z", "2025-12-14T10:30:00Z", idempotency_key="n1")
    appt_id = r['appointment_id']

    # Process until outbox drained
    while store.outbox:
        worker.run_once()

    appt = service.get_appointment(appt_id)
    assert appt.status == "NOTIFICATION_FAILED"
    assert notification_mock.calls_count(appt_id) == 3  # initial + 2 retries
