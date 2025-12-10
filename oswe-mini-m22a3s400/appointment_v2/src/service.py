import json
import time
import uuid
import logging
from functools import wraps

import sqlite3

from src import db

logger = logging.getLogger("appointment_v2")
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s %(levelname)s %(request_id)s %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class CircuitBreaker:
    def __init__(self, threshold=3, window_sec=10, reset_sec=5):
        self.threshold = threshold
        self.window_sec = window_sec
        self.reset_sec = reset_sec
        self.failures = []
        self.open_until = 0

    def record_failure(self):
        now = time.time()
        self.failures = [t for t in self.failures if now - t < self.window_sec]
        self.failures.append(now)
        if len(self.failures) >= self.threshold:
            self.open_until = now + self.reset_sec

    def allow(self):
        now = time.time()
        if now < self.open_until:
            return False
        return True


def with_request_id(func):
    @wraps(func)
    def wrapper(self, *a, **kw):
        request_id = kw.pop("request_id", str(uuid.uuid4()))
        extra = {"request_id": request_id}
        try:
            return func(self, *a, request_id=request_id, **kw)
        except Exception as e:
            logger.exception("uncaught", extra=extra)
            raise
    return wrapper


class AppointmentService:
    def __init__(self, calendar_client, payment_client):
        self.calendar = calendar_client
        self.payment = payment_client
        db.init_db()
        self.metrics = {"retries": 0, "success": 0, "failures": 0}
        self.circuit = CircuitBreaker()

    def _log(self, message, request_id=None, level="info", **kwargs):
        # allow logging without explicit request_id (generate when missing)
        if request_id is None:
            request_id = kwargs.pop('request_id', str(uuid.uuid4()))
        msg = message + " " + json.dumps(kwargs)
        extra = {"request_id": request_id}
        if level == "info":
            logger.info(msg, extra=extra)
        else:
            logger.error(msg, extra=extra)

    def _insert_outbox(self, appointment_id, event_type, payload):
        conn = db.get_conn()
        c = conn.cursor()
        c.execute('INSERT INTO outbox (appointment_id, event_type, payload) VALUES (?,?,?)',
                  (appointment_id, event_type, json.dumps(payload)))
        conn.commit()
        conn.close()

    @with_request_id
    def schedule(self, appointment_request, request_id=None):
        # idempotency
        idempotency_key = appointment_request.get("idempotency_key")
        appointment_id = appointment_request.get("appointment_id") or str(uuid.uuid4())
        conn = db.get_conn()
        c = conn.cursor()
        c.execute('SELECT status FROM appointments WHERE id = ?', (appointment_id,))
        r = c.fetchone()
        if r:
            self._log("idempotent hit", request_id, status=r[0])
            conn.close()
            return {"appointment_id": appointment_id, "status": r[0], "idempotent": True}

        if not self.circuit.allow():
            self.metrics["failures"] += 1
            raise RuntimeError("Circuit open")

        try:
            # check calendar availability (may raise)
            timeslot = appointment_request["timeslot"]
            self._log("checking calendar", request_id, timeslot=timeslot)
            self.calendar.reserve(timeslot)

            # charge payment (may retry on transient failures)
            attempt = 0
            while True:
                try:
                    attempt += 1
                    self.payment.charge(appointment_request["amount"], idempotency_key)
                    break
                except self.payment.TransientError as e:
                    self.metrics["retries"] += 1
                    self._log("payment transient failure, retrying", request_id, attempt=attempt)
                    if attempt >= 3:
                        raise
                    time.sleep(0.05 * attempt)
                except Exception:
                    raise

            # persist appointment
            c.execute('INSERT INTO appointments (id, request_id, customer, timeslot, status, metadata) VALUES (?,?,?,?,?,?)',
                      (appointment_id, request_id, appointment_request.get("customer"), timeslot, "CONFIRMED", json.dumps({})))
            conn.commit()
            conn.close()

            # write to outbox
            self._insert_outbox(appointment_id, "APPOINTMENT_CONFIRMED", {"appointment_id": appointment_id})

            self.metrics["success"] += 1
            self._log("appointment scheduled", request_id, appointment_id=appointment_id)
            return {"appointment_id": appointment_id, "status": "CONFIRMED"}

        except Exception as e:
            conn.close()
            self.metrics["failures"] += 1
            # compensation: try to release calendar if reserved
            try:
                self.calendar.release(timeslot)
            except Exception:
                self._log("calendar release failed", request_id, error=str(e), level="error")
            self.circuit.record_failure()
            raise

    def poll_outbox(self):
        # dispatch events and mark dispatched
        conn = db.get_conn()
        c = conn.cursor()
        c.execute('SELECT id, appointment_id, event_type, payload FROM outbox WHERE dispatched = 0')
        rows = c.fetchall()
        dispatched = []
        for r in rows:
            id_, appointment_id, event_type, payload = r
            # simulate successful dispatch
            self._log("dispatching outbox", appointment_id=appointment_id, event_type=event_type)
            c.execute('UPDATE outbox SET dispatched = 1 WHERE id = ?', (id_,))
            dispatched.append((appointment_id, event_type))
        conn.commit()
        conn.close()
        return dispatched

    def reconcile(self):
        # simple reconciliation: ensure outbox empty
        conn = db.get_conn()
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM outbox WHERE dispatched = 0')
        pending = c.fetchone()[0]
        conn.close()
        return {"pending_outbox": pending}
