"""
Model cache and versioning for MNIST Classifier v2.

Provides:
- Model version management
- Lazy loading and caching
- Model checksums for validation
"""

import numpy as np
import hashlib
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
import os


class ModelCache:
    """Load and cache model weights with version tracking."""
    
    def __init__(self, default_model_path: str, cache_ttl_sec: int = 3600):
        """
        Initialize model cache.
        
        Args:
            default_model_path: Default path to model weights
            cache_ttl_sec: Cache time-to-live in seconds
        """
        self.default_model_path = default_model_path
        self.cache_ttl_sec = cache_ttl_sec
        
        # Cache structure: {model_version: {weights, checksum, loaded_at, ...}}
        self.cache: Dict[str, Dict] = {}
    
    def _compute_checksum(self, weights_dict: Dict) -> str:
        """Compute checksum of model weights."""
        try:
            # Serialize weights and compute SHA256
            serialized = str(sorted(weights_dict.items())).encode('utf-8')
            return hashlib.sha256(serialized).hexdigest()[:16]
        except Exception:
            return "unknown"
    
    def load_model(
        self,
        model_version: str = "v2.0.0",
        model_path: Optional[str] = None
    ) -> Tuple[Dict, Dict]:
        """
        Load model weights (cached if available and not expired).
        
        Args:
            model_version: Version identifier (e.g., 'v2.0.0')
            model_path: Optional override path; uses default if None
            
        Returns:
            Tuple of (weights_dict, metadata)
            - weights_dict: {w1, b1, w2, b2} numpy arrays
            - metadata: {version, checksum, loaded_at, cache_hit}
            
        Raises:
            FileNotFoundError: If model file doesn't exist
            ValueError: If model is corrupt
        """
        path = model_path or self.default_model_path
        
        # Check cache
        if model_version in self.cache:
            cache_entry = self.cache[model_version]
            loaded_at = cache_entry['loaded_at']
            age_sec = (datetime.utcnow() - loaded_at).total_seconds()
            
            if age_sec < self.cache_ttl_sec:
                # Cache hit
                return cache_entry['weights'], {
                    'version': model_version,
                    'checksum': cache_entry['checksum'],
                    'loaded_at': loaded_at.isoformat(),
                    'cache_hit': True,
                    'age_sec': age_sec
                }
            else:
                # Cache expired
                del self.cache[model_version]
        
        # Load from disk
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model file not found: {path}")
        
        try:
            weights_dict = np.load(path, allow_pickle=True).item()
        except Exception as e:
            raise ValueError(f"Failed to load model: {str(e)}")
        
        # Validate structure
        required_keys = {'w1', 'b1', 'w2', 'b2'}
        if not required_keys.issubset(weights_dict.keys()):
            raise ValueError(f"Model missing keys: {required_keys}")
        
        # Compute checksum and cache
        checksum = self._compute_checksum(weights_dict)
        self.cache[model_version] = {
            'weights': weights_dict,
            'checksum': checksum,
            'loaded_at': datetime.utcnow(),
            'path': path
        }
        
        return weights_dict, {
            'version': model_version,
            'checksum': checksum,
            'loaded_at': datetime.utcnow().isoformat(),
            'cache_hit': False,
            'age_sec': 0.0
        }
    
    def clear_cache(self, model_version: Optional[str] = None):
        """
        Clear cache for specific version or all versions.
        
        Args:
            model_version: Specific version to clear, or None to clear all
        """
        if model_version:
            if model_version in self.cache:
                del self.cache[model_version]
        else:
            self.cache.clear()
    
    def get_cache_stats(self) -> Dict:
        """Get cache statistics."""
        stats = {
            'cached_versions': list(self.cache.keys()),
            'total_cached': len(self.cache),
            'cache_ttl_sec': self.cache_ttl_sec
        }
        
        for version, entry in self.cache.items():
            age_sec = (datetime.utcnow() - entry['loaded_at']).total_seconds()
            stats[f'{version}_age_sec'] = age_sec
            stats[f'{version}_checksum'] = entry['checksum']
        
        return stats
