import time
import threading
import uuid
from typing import Dict, Any, Optional

# Simple in-memory appointment store for integration tests
class AppointmentService:
    def __init__(self, external_calendar):
        # store appointments by id
        self.store: Dict[str, Dict[str, Any]] = {}
        # outbox for events to send to external systems
        self.outbox: list[Dict[str, Any]] = []
        # idempotency key map: key -> appointment_id
        self.idempotency: Dict[str, str] = {}
        self.external_calendar = external_calendar

    def _log(self, msg: str):
        print(f"[AppointmentService] {msg}")

    def create_appointment(self, payload: Dict[str, Any], idempotency_key: Optional[str] = None, retry_attempts: int = 3, backoff_seconds: float = 0.1) -> Dict[str, Any]:
        # idempotency: return same appointment if same key used
        if idempotency_key and idempotency_key in self.idempotency:
            appt_id = self.idempotency[idempotency_key]
            self._log(f"Idempotent request: returning existing appointment {appt_id}")
            return self.store[appt_id]

        appt_id = str(uuid.uuid4())
        appt = {
            "id": appt_id,
            "title": payload.get("title"),
            "start": payload.get("start"),
            "end": payload.get("end"),
            "status": "PENDING_EXTERNAL",
            "created_at": time.time(),
            "attempts": 0,
        }
        self.store[appt_id] = appt
        if idempotency_key:
            self.idempotency[idempotency_key] = appt_id

        # push to outbox
        event = {"type": "CREATE_APPOINTMENT", "appointment_id": appt_id, "payload": appt}
        self.outbox.append(event)

        # Try to send to external calendar with retry+backoff, circuit-breaker simulated by exception
        for attempt in range(1, retry_attempts + 1):
            try:
                self._log(f"Attempt {attempt} to send to external calendar for {appt_id}")
                self.external_calendar.create_event(appt)
                appt["status"] = "CONFIRMED"
                self._log(f"Appointment {appt_id} confirmed in external calendar")
                break
            except self.external_calendar.TemporaryFailure as e:
                appt["attempts"] = attempt
                self._log(f"Temporary failure: {e}, backoff {backoff_seconds}")
                time.sleep(backoff_seconds)
                backoff_seconds *= 2
            except Exception as e:
                appt["status"] = "EXTERNAL_FAILED"
                self._log(f"Permanent failure when creating external event: {e}")
                break
        else:
            # All retries exhausted
            appt["status"] = "EXTERNAL_RETRY_EXHAUSTED"

        return appt

    def cancel_appointment(self, appointment_id: str, compensation: bool = True) -> Dict[str, Any]:
        appt = self.store.get(appointment_id)
        if not appt:
            raise KeyError("Appointment not found")
        # mark as cancelling
        appt["status"] = "CANCELLING"
        try:
            self.external_calendar.delete_event(appt)
            appt["status"] = "CANCELLED"
        except self.external_calendar.NotFound:
            # already deleted
            appt["status"] = "CANCELLED"
        except self.external_calendar.TemporaryFailure:
            # leave as cancelling for later compensation (Saga)
            appt["status"] = "CANCELLATION_PENDING"
        return appt

    def reconcile_outbox(self):
        # Process pending outbox entries (simple retry)
        remaining = []
        for ev in self.outbox:
            try:
                if ev["type"] == "CREATE_APPOINTMENT":
                    self.external_calendar.create_event(ev["payload"])  # may raise
                # if success, drop
                continue
            except Exception as e:
                remaining.append(ev)
        self.outbox = remaining

    def get(self, appointment_id: str) -> Optional[Dict[str, Any]]:
        return self.store.get(appointment_id)
