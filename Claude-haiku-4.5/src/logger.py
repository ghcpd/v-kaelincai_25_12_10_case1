"""
Structured logging module for MNIST Classifier v2.

Provides:
- JSON-formatted log output with request context
- Sensitive data masking (user_id, session_id)
- Structured fields: timestamp, level, request_id, component, event_type, data, context
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional


class StructuredLogger:
    """Structured logging with JSON output and PII masking."""
    
    SENSITIVE_FIELDS = {'user_id', 'session_id', 'password', 'token', 'api_key', 'image_path'}
    
    def __init__(self, component: str, log_file: Optional[str] = None):
        """
        Initialize structured logger.
        
        Args:
            component: Component name (e.g., 'MNISTClassifierV2', 'APIHandler')
            log_file: Optional file path to write JSONL logs
        """
        self.component = component
        self.log_file = log_file
        self.logger = logging.getLogger(component)
        self.logger.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(logging.Formatter('%(message)s'))
        self.logger.addHandler(console_handler)
        
        # File handler (if specified)
        if log_file:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(logging.Formatter('%(message)s'))
            self.logger.addHandler(file_handler)
    
    def _mask_sensitive_data(self, data: Dict) -> Dict:
        """Mask sensitive fields in data dictionary."""
        masked = {}
        for key, value in data.items():
            if key in self.SENSITIVE_FIELDS:
                masked[key] = "[REDACTED]"
            elif isinstance(value, dict):
                masked[key] = self._mask_sensitive_data(value)
            else:
                masked[key] = value
        return masked
    
    def _format_log_entry(
        self,
        level: str,
        message: str,
        event_type: Optional[str] = None,
        request_id: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None,
        exception: Optional[Exception] = None
    ) -> str:
        """Format log entry as JSON."""
        entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': level,
            'component': self.component,
            'message': message
        }
        
        if request_id:
            entry['request_id'] = request_id
        
        if event_type:
            entry['event_type'] = event_type
        
        if data:
            entry['data'] = self._mask_sensitive_data(data)
        
        if context:
            entry['context'] = self._mask_sensitive_data(context)
        
        if exception:
            entry['exception'] = {
                'type': type(exception).__name__,
                'message': str(exception)
            }
        
        return json.dumps(entry)
    
    def debug(
        self,
        message: str,
        request_id: Optional[str] = None,
        event_type: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None
    ):
        """Log debug message."""
        log_entry = self._format_log_entry('DEBUG', message, event_type, request_id, data, context)
        self.logger.debug(log_entry)
    
    def info(
        self,
        message: str,
        request_id: Optional[str] = None,
        event_type: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None
    ):
        """Log info message."""
        log_entry = self._format_log_entry('INFO', message, event_type, request_id, data, context)
        self.logger.info(log_entry)
    
    def warning(
        self,
        message: str,
        request_id: Optional[str] = None,
        event_type: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None,
        exception: Optional[Exception] = None
    ):
        """Log warning message."""
        log_entry = self._format_log_entry('WARNING', message, event_type, request_id, data, context, exception)
        self.logger.warning(log_entry)
    
    def error(
        self,
        message: str,
        request_id: Optional[str] = None,
        event_type: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None,
        exception: Optional[Exception] = None
    ):
        """Log error message."""
        log_entry = self._format_log_entry('ERROR', message, event_type, request_id, data, context, exception)
        self.logger.error(log_entry)
    
    def critical(
        self,
        message: str,
        request_id: Optional[str] = None,
        event_type: Optional[str] = None,
        data: Optional[Dict] = None,
        context: Optional[Dict] = None,
        exception: Optional[Exception] = None
    ):
        """Log critical message."""
        log_entry = self._format_log_entry('CRITICAL', message, event_type, request_id, data, context, exception)
        self.logger.critical(log_entry)
