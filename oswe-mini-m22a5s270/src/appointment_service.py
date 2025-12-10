import json
import logging
import time
import uuid
import os
from typing import Dict, Any

import requests

logger = logging.getLogger('appointment_service')
handler = logging.StreamHandler()
formatter = logging.Formatter('%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
# also write to logs/log_post.txt for test observability
os.makedirs('logs', exist_ok=True)
file_handler = logging.FileHandler('logs/log_post.txt')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)
logger.setLevel(logging.INFO)


class Outbox:
    def __init__(self):
        self.entries = []

    def add(self, entry: Dict[str, Any]):
        self.entries.append(entry)


class AppointmentService:
    def __init__(self, downstream_url: str, timeout: float = 1.0, max_retries: int = 3):
        self.downstream_url = downstream_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.idempotency_store = set()
        self.outbox = Outbox()
        self.metrics = {'requests': 0, 'retries': 0, 'success': 0, 'failures': 0, 'idempotent_hits': 0}

    def _log(self, level: str, payload: Dict[str, Any]):
        # Structured log with masked sensitive fields
        entry = payload.copy()
        if 'patient' in entry:
            entry['patient'] = entry['patient'][0] + '***'
        logger.info(json.dumps(entry))

    def create_appointment(self, data: Dict[str, Any], idempotency_key: str = None) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())
        self.metrics['requests'] += 1
        if idempotency_key and idempotency_key in self.idempotency_store:
            self.metrics['idempotent_hits'] += 1
            self._log('info', {'request_id': request_id, 'event': 'idempotent_hit', 'idempotency_key': idempotency_key})
            return {'status': 'idempotent', 'request_id': request_id}

        try:
            resp = self._call_downstream(data)
            self.metrics['success'] += 1
            if idempotency_key:
                self.idempotency_store.add(idempotency_key)
            self._log('info', {'request_id': request_id, 'event': 'success', 'downstream_status': resp.status_code})
            return {'status': 'ok', 'request_id': request_id, 'downstream_status': resp.status_code}
        except Exception as e:
            # push to outbox for retry or manual reconciliation
            self.metrics['failures'] += 1
            self.outbox.add({'request_id': request_id, 'data': data, 'error': str(e)})
            self._log('error', {'request_id': request_id, 'event': 'failed', 'error': str(e)})
            raise

    def _call_downstream(self, data: Dict[str, Any]):
        attempt = 0
        backoff = 0.1
        while attempt <= self.max_retries:
            try:
                resp = requests.post(self.downstream_url, json=data, timeout=self.timeout)
                if resp.status_code == 200:
                    return resp
                if resp.status_code == 202:
                    # treat as accepted/pending - poll will be needed by caller in real system
                    return resp
                # for 5xx, raise to trigger retry
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                self.metrics['retries'] += 1
                attempt += 1
                if attempt > self.max_retries:
                    raise
                time.sleep(backoff)
                backoff *= 2
