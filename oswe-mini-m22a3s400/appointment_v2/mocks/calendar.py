import time

class CalendarError(Exception):
    pass


class MockCalendar:
    def __init__(self, fail=False, delay=0):
        self.reserved = set()
        self.fail = fail
        self.delay = delay

    def reserve(self, timeslot):
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise CalendarError("calendar unavailable")
        if timeslot in self.reserved:
            raise CalendarError("timeslot occupied")
        self.reserved.add(timeslot)

    def release(self, timeslot):
        if timeslot in self.reserved:
            self.reserved.remove(timeslot)
