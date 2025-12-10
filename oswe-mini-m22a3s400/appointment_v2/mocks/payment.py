import random
import time

class PaymentError(Exception):
    pass

class TransientError(PaymentError):
    pass


class MockPayment:
    # expose the TransientError exception as a class attribute for callers
    TransientError = TransientError

    def __init__(self, fail_rate=0.0, transient_fail_rate=0.0, delay=0):
        self.fail_rate = fail_rate
        self.transient_fail_rate = transient_fail_rate
        self.delay = delay
        self.charges = {}

    def charge(self, amount, idempotency_key=None):
        if self.delay:
            time.sleep(self.delay)
        if idempotency_key and idempotency_key in self.charges:
            return self.charges[idempotency_key]

        r = random.random()
        if r < self.transient_fail_rate:
            raise TransientError("transient gateway error")
        if r < self.fail_rate + self.transient_fail_rate:
            raise PaymentError("permanent failure")
        receipt = {"amount": amount, "status": "PAID"}
        if idempotency_key:
            self.charges[idempotency_key] = receipt
        return receipt
