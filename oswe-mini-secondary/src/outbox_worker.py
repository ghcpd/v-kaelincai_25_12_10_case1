"""Outbox worker: consumes in-memory outbox events, invokes mocks (calendar/notification), and implements retries/compensation."""
import time
import random
from typing import Dict, Any

from .appointment_service import InMemoryStore
from mocks import calendar_mock, notification_mock


class OutboxWorker:
    def __init__(self, store: InMemoryStore, max_retries: int = 3, backoff_base: float = 0.1):
        self.store = store
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    def _backoff(self, attempt: int):
        # Exponential backoff with jitter
        base = self.backoff_base * (2 ** attempt)
        jitter = random.random() * base * 0.1
        time.sleep(base + jitter)

    def run_once(self):
        """Process a single outbox event (claim-first semantics in-memory)."""
        if not self.store.outbox:
            return None

        event = self.store.outbox.pop(0)
        event_type = event.get("type")
        appt_id = event.get("appointment_id")
        attempt = event.get("attempt", 0)

        # Calendar reservation
        if event_type == "calendar.reserve":
            success, detail = calendar_mock.reserve(appt_id, attempt)
            if success:
                # Mark appointment reserved and queue next step
                self.store.appointments[appt_id].status = "RESERVED"
                # After reserved, auto-confirm for this demo and queue notification
                self.store.appointments[appt_id].status = "CONFIRMED"
                self.store.outbox.append({"type": "notification.send", "appointment_id": appt_id, "attempt": 0})
                return {"ok": True, "event": event, "detail": detail}
            else:
                if attempt + 1 <= self.max_retries:
                    # retry
                    event['attempt'] = attempt + 1
                    self.store.outbox.append(event)
                    self._backoff(attempt)
                    return {"ok": False, "retry": True, "event": event, "detail": detail}
                else:
                    # Exhausted retries — mark appointment FAILED
                    self.store.appointments[appt_id].status = "FAILED"
                    # Enqueue compensation if needed (no-op for demo)
                    return {"ok": False, "retry": False, "event": event, "detail": detail}

        if event_type == "notification.send":
            success, detail = notification_mock.send(appt_id, attempt)
            if success:
                # Mark notification delivered
                self.store.appointments[appt_id].status = "NOTIFIED"
                return {"ok": True, "event": event, "detail": detail}
            else:
                if attempt + 1 <= self.max_retries:
                    event['attempt'] = attempt + 1
                    self.store.outbox.append(event)
                    self._backoff(attempt)
                    return {"ok": False, "retry": True, "event": event, "detail": detail}
                else:
                    # mark notification failed after retries
                    self.store.appointments[appt_id].status = "NOTIFICATION_FAILED"
                    return {"ok": False, "retry": False, "event": event, "detail": detail}

        return {"ok": False, "event": event, "detail": "unknown_event"}
