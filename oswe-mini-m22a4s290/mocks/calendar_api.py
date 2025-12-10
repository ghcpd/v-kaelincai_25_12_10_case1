import random
import time

class TemporaryFailure(Exception):
    pass

class NotFound(Exception):
    pass

class MockCalendarAPI:
    """Simulated external calendar API.

    Modes:
    - succeed: always succeed
    - flaky: sometimes raise TemporaryFailure for create
    - delay: respond with latency
    - fail_permanent: raise generic Exception (permanent)
    """
    def __init__(self, mode="succeed", fail_rate=0.3, delay_seconds=0.05):
        self.mode = mode
        self.fail_rate = fail_rate
        self.delay_seconds = delay_seconds
        self.events = {}
        # expose exception classes as attributes so callers can reference them as
        # self.external_calendar.TemporaryFailure (simpler integration with callers)
        self.TemporaryFailure = TemporaryFailure
        self.NotFound = NotFound

    def _maybe_delay(self):
        if self.mode == "delay":
            time.sleep(self.delay_seconds)

    def create_event(self, appt):
        self._maybe_delay()
        if self.mode == "succeed":
            self.events[appt["id"]] = appt
            return True
        if self.mode == "flaky":
            if random.random() < self.fail_rate:
                raise TemporaryFailure("transient network error")
            self.events[appt["id"]] = appt
            return True
        if self.mode == "fail_permanent":
            raise Exception("permanent failure from calendar")
        if self.mode == "delay":
            self.events[appt["id"]] = appt
            return True

    def delete_event(self, appt):
        self._maybe_delay()
        if appt["id"] not in self.events:
            raise NotFound("event not found")
        # simulate flaky deletion
        if self.mode == "flaky" and random.random() < self.fail_rate:
            raise TemporaryFailure("delete transient error")
        del self.events[appt["id"]]
        return True
