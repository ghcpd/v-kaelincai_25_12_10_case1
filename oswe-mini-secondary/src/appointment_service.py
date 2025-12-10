"""
Lightweight in-memory Appointment Service + transactional outbox

This is a small demonstration runtime to exercise the design discussed earlier.
It is NOT a production-ready system — it's a scaffold for tests and design validation.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class Appointment:
    appointment_id: str
    user_id: str
    start_time: str
    end_time: str
    status: str
    idempotency_key: Optional[str] = None
    created_at: float = field(default_factory=time.time)


class InMemoryStore:
    def __init__(self):
        self.appointments: Dict[str, Appointment] = {}
        self.idempotency_index: Dict[str, str] = {}  # idempotency_key -> appointment_id
        self.outbox: List[Dict[str, Any]] = []


class AppointmentService:
    def __init__(self, store: Optional[InMemoryStore] = None, retries: int = 3):
        self.store = store or InMemoryStore()
        self.retries = retries

    def create_appointment(self, user_id: str, start_time: str, end_time: str, idempotency_key: Optional[str] = None) -> Dict:
        """Create appointment (idempotent) — writes an appointment row and outbox event in-memory.

        Returns: dict with appointment_id and status
        """
        if idempotency_key and idempotency_key in self.store.idempotency_index:
            # idempotent hit — return existing appointment
            appt_id = self.store.idempotency_index[idempotency_key]
            appt = self.store.appointments[appt_id]
            return {"appointment_id": appt.appointment_id, "status": appt.status}

        appt_id = str(uuid.uuid4())
        appt = Appointment(appointment_id=appt_id, user_id=user_id, start_time=start_time, end_time=end_time, status="PENDING_RESERVE", idempotency_key=idempotency_key)

        # Transactional write (simulated): appointment + outbox event
        self.store.appointments[appt_id] = appt
        if idempotency_key:
            self.store.idempotency_index[idempotency_key] = appt_id

        event = {"type": "calendar.reserve", "appointment_id": appt_id, "attempt": 0}
        self.store.outbox.append(event)

        return {"appointment_id": appt_id, "status": appt.status}

    def get_appointment(self, appointment_id: str) -> Optional[Appointment]:
        return self.store.appointments.get(appointment_id)

    def mark_status(self, appointment_id: str, status: str):
        appt = self.store.appointments.get(appointment_id)
        if appt:
            appt.status = status
