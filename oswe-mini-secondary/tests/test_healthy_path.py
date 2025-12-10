import time

from src.appointment_service import AppointmentService, InMemoryStore
from src.outbox_worker import OutboxWorker
from mocks import calendar_mock, notification_mock


def test_healthy_path():
    calendar_mock.reset(fail_for_n=0)
    notification_mock.reset(fail_for_n=0)

    store = InMemoryStore()
    service = AppointmentService(store)
    worker = OutboxWorker(store)

    r = service.create_appointment(user_id="user-1", start_time="2025-12-11T10:00:00Z", end_time="2025-12-11T10:30:00Z", idempotency_key="k1")
    appt_id = r['appointment_id']

    # Process outbox until clear
    while store.outbox:
        res = worker.run_once()
    appt = service.get_appointment(appt_id)

    assert appt is not None
    assert appt.status in ("NOTIFIED", "CONFIRMED")
    assert calendar_mock.calls_count(appt_id) == 1
    assert notification_mock.calls_count(appt_id) == 1
