"""
Request validator and circuit breaker for MNIST Classifier v2.

Provides:
- Input schema validation (request_id, image_path, timeout_ms)
- Path sanitization (prevent directory traversal)
- Circuit breaker pattern (detect cascading failures)
"""

import re
import os
from typing import Optional, Tuple, Dict
from datetime import datetime, timedelta


class RequestValidator:
    """Validate request payloads against schema."""
    
    @staticmethod
    def validate_request_id(request_id: str) -> Tuple[bool, Optional[str]]:
        """
        Validate request_id format.
        
        Args:
            request_id: Request ID string
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not request_id:
            return False, "request_id cannot be empty"
        
        if len(request_id) > 256:
            return False, f"request_id too long: {len(request_id)} > 256"
        
        # Allow alphanumeric, hyphens, underscores, colons
        if not re.match(r'^[a-zA-Z0-9\-_:]+$', request_id):
            return False, "request_id contains invalid characters"
        
        return True, None
    
    @staticmethod
    def validate_image_path(image_path: str) -> Tuple[bool, Optional[str]]:
        """
        Validate and sanitize image path.
        
        Args:
            image_path: Image file path
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not image_path:
            return False, "image_path cannot be empty"
        
        if len(image_path) > 1024:
            return False, "image_path too long"
        
        # Check for path traversal
        if '..' in image_path:
            return False, "Path traversal detected (..)"
        
        # Check for suspicious patterns
        if image_path.startswith('~'):
            return False, "Home directory expansion not allowed"
        
        return True, None
    
    @staticmethod
    def validate_timeout_ms(timeout_ms: float) -> Tuple[bool, Optional[str]]:
        """
        Validate timeout value.
        
        Args:
            timeout_ms: Timeout in milliseconds
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            timeout_val = float(timeout_ms)
        except (ValueError, TypeError):
            return False, f"timeout_ms must be numeric, got {type(timeout_ms).__name__}"
        
        if timeout_val < 100:
            return False, f"timeout_ms too small: {timeout_val} < 100"
        
        if timeout_val > 60000:
            return False, f"timeout_ms too large: {timeout_val} > 60000"
        
        return True, None
    
    @staticmethod
    def validate_model_version(model_version: str) -> Tuple[bool, Optional[str]]:
        """
        Validate semantic version format.
        
        Args:
            model_version: Version string (e.g., '2.0.0')
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not model_version:
            return False, "model_version cannot be empty"
        
        # Check semantic version format: X.Y.Z
        if not re.match(r'^\d+\.\d+\.\d+$', model_version):
            return False, f"Invalid semantic version format: {model_version}"
        
        return True, None


class CircuitBreaker:
    """
    Circuit breaker to prevent cascading failures.
    
    States: CLOSED → (failures ≥ threshold) → OPEN → (timeout) → HALF_OPEN → (success) → CLOSED
    """
    
    STATES = {'CLOSED', 'OPEN', 'HALF_OPEN'}
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout_sec: int = 30,
        success_threshold: int = 2
    ):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures to trigger OPEN state
            recovery_timeout_sec: Seconds to wait before trying HALF_OPEN
            success_threshold: Number of successes to close circuit
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec
        self.success_threshold = success_threshold
        
        self.state = 'CLOSED'
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
        self.opened_at = None
    
    def record_success(self):
        """Record successful operation."""
        if self.state == 'CLOSED':
            self.failure_count = 0
            self.success_count = 0
        elif self.state == 'HALF_OPEN':
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                self.state = 'CLOSED'
                self.failure_count = 0
                self.success_count = 0
    
    def record_failure(self):
        """Record failed operation."""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.state == 'CLOSED':
            if self.failure_count >= self.failure_threshold:
                self.state = 'OPEN'
                self.opened_at = datetime.utcnow()
        elif self.state == 'HALF_OPEN':
            self.state = 'OPEN'
            self.opened_at = datetime.utcnow()
    
    def can_execute(self) -> Tuple[bool, str]:
        """
        Check if operation can execute.
        
        Returns:
            Tuple of (can_execute, state_description)
        """
        if self.state == 'CLOSED':
            return True, 'CLOSED'
        
        elif self.state == 'OPEN':
            if self.opened_at is None:
                return False, f'OPEN (failures={self.failure_count})'
            
            elapsed = datetime.utcnow() - self.opened_at
            if elapsed.total_seconds() >= self.recovery_timeout_sec:
                self.state = 'HALF_OPEN'
                self.success_count = 0
                return True, 'HALF_OPEN (trying recovery)'
            else:
                remaining = self.recovery_timeout_sec - elapsed.total_seconds()
                return False, f'OPEN (retrying in {remaining:.1f}s)'
        
        elif self.state == 'HALF_OPEN':
            return True, f'HALF_OPEN ({self.success_count}/{self.success_threshold} successes)'
        
        return False, f'UNKNOWN STATE: {self.state}'
    
    def get_state(self) -> Dict:
        """Get current circuit breaker state."""
        return {
            'state': self.state,
            'failure_count': self.failure_count,
            'success_count': self.success_count,
            'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None,
            'opened_at': self.opened_at.isoformat() if self.opened_at else None
        }
