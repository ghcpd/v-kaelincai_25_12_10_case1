from src.appointment_service import AppointmentService, InMemoryStore
from mocks import calendar_mock


def test_idempotent_create():
    calendar_mock.reset(fail_for_n=0)
    store = InMemoryStore()
    service = AppointmentService(store)

    r1 = service.create_appointment("user-1", "2025-12-11T09:00:00Z", "2025-12-11T09:30:00Z", idempotency_key="dup-key")
    r2 = service.create_appointment("user-1", "2025-12-11T09:00:00Z", "2025-12-11T09:30:00Z", idempotency_key="dup-key")

    assert r1['appointment_id'] == r2['appointment_id']
    # only one outbox event should exist despite two calls
    assert len(store.outbox) == 1
