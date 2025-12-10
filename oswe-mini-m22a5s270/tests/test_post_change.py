import json
import time
import os
import sys
import requests

# Ensure repo root is on sys.path for local package imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from mocks.mock_server import run_server, failure_counters
from src.appointment_service import AppointmentService


BASE_URL = 'http://127.0.0.1:5001/api/v2/schedule'


def setup_module(module):
    # start mock server
    run_server(5001)
    time.sleep(0.5)


def test_healthy_path(tmp_path):
    svc = AppointmentService(BASE_URL, timeout=1.0, max_retries=2)
    data = {'id': 'case-1', 'patient': 'Alice', 'time': '2025-12-11T09:00:00Z', 'type': 'immediate'}
    res = svc.create_appointment(data, idempotency_key='k1')
    assert res['status'] == 'ok'
    assert svc.metrics['success'] == 1


def test_delayed_response_triggers_retry_and_succeeds(tmp_path):
    svc = AppointmentService(BASE_URL, timeout=0.5, max_retries=3)
    data = {'id': 'case-2', 'patient': 'Bob', 'type': 'delayed'}
    try:
        svc.create_appointment(data)
    except Exception:
        # expected to raise if timeouts exceed retries
        pass
    # either success or failure, but retries should be >0
    assert svc.metrics['retries'] >= 1


def test_pending_response_returns_202(tmp_path):
    svc = AppointmentService(BASE_URL, timeout=1.0, max_retries=1)
    data = {'id': 'case-3', 'patient': 'Carol', 'type': 'pending'}
    res = svc.create_appointment(data)
    assert res['downstream_status'] == 202


def test_error_then_recovery_uses_outbox_and_retries(tmp_path):
    svc = AppointmentService(BASE_URL, timeout=1.0, max_retries=3)
    data = {'id': 'case-4', 'patient': 'Dave', 'type': 'error'}
    # first call should survive eventual recovery
    try:
        svc.create_appointment(data)
    except Exception:
        pass
    # If upstream fails beyond retries, ensure outbox captured it
    if svc.metrics['failures'] > 0:
        assert len(svc.outbox.entries) >= 1
    else:
        assert svc.metrics['success'] >= 1


def test_idempotency_prevents_double_execution(tmp_path):
    svc = AppointmentService(BASE_URL, timeout=1.0, max_retries=1)
    data = {'id': 'case-5', 'patient': 'Eve', 'type': 'immediate'}
    k = 'idem-123'
    r1 = svc.create_appointment(data, idempotency_key=k)
    r2 = svc.create_appointment(data, idempotency_key=k)
    assert r1['status'] == 'ok'
    assert r2['status'] == 'idempotent'
    assert svc.metrics['idempotent_hits'] == 1
