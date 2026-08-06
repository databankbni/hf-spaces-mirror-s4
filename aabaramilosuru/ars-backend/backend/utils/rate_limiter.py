"""
ARS Nepal - Rate Limiter
Simple in-memory rate limiter with configurable limits
"""

import time
import threading
from functools import wraps
from flask import request, jsonify
from utils.response import error

# Thread-safe storage for rate limiting
_lock = threading.Lock()
_rate_store = {}  # {key: [(timestamp, count), ...]}


class RateLimiter:
    """Simple in-memory sliding window rate limiter.
    Can be used as a decorator directly on Flask routes.
    """

    def __init__(self, requests_per_minute=60, burst=10):
        self.requests_per_minute = requests_per_minute
        self.window = 60  # sliding window in seconds
        self.burst = burst  # max requests in a short burst

    def is_allowed(self, key: str) -> bool:
        """Check if request is allowed for given key"""
        now = time.time()
        with _lock:
            if key not in _rate_store:
                _rate_store[key] = []

            # Clean expired entries
            cutoff = now - self.window
            _rate_store[key] = [ts for ts in _rate_store[key] if ts > cutoff]

            # Check burst limit (requests in last 2 seconds)
            burst_cutoff = now - 2
            burst_count = sum(1 for ts in _rate_store[key] if ts > burst_cutoff)
            if burst_count >= self.burst:
                return False

            # Check sustained limit
            if len(_rate_store[key]) >= self.requests_per_minute:
                return False

            # Record this request
            _rate_store[key].append(now)
            return True

    def __call__(self, f):
        """Allow RateLimiter instance to be used as a decorator."""
        @wraps(f)
        def wrapper(*args, **kwargs):
            client_key = RateLimiter.get_client_key()
            if not self.is_allowed(client_key):
                return error(
                    "Rate limit exceeded. Please slow down.",
                    429,
                )
            return f(*args, **kwargs)
        return wrapper

    @staticmethod
    def get_client_key() -> str:
        """Get unique key for the current client"""
        # Use user ID if authenticated, otherwise IP
        try:
            from flask_jwt_extended import get_jwt_identity
            identity = get_jwt_identity()
            if identity:
                return f"user:{identity}"
        except Exception:
            pass
        return f"ip:{request.remote_addr or 'unknown'}"

    @staticmethod
    def get_endpoint_key() -> str:
        """Get unique key for current endpoint"""
        return f"{request.method}:{request.path}"


def rate_limit(requests_per_minute=60, burst=10):
    """Decorator that applies rate limiting to a route"""
    limiter = RateLimiter(requests_per_minute=requests_per_minute, burst=burst)

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            client_key = RateLimiter.get_client_key()
            if not limiter.is_allowed(client_key):
                return error(
                    "Rate limit exceeded. Please slow down.",
                    429,
                )
            return f(*args, **kwargs)
        return wrapper
    return decorator


# Pre-configured limiters for different endpoint types
auth_limiter = RateLimiter(requests_per_minute=10, burst=3)     # Strict: auth endpoints
api_limiter = RateLimiter(requests_per_minute=120, burst=20)   # Moderate: general API
upload_limiter = RateLimiter(requests_per_minute=10, burst=2)  # Strict: uploads
admin_limiter = RateLimiter(requests_per_minute=200, burst=30) # Generous: admin

# Additional aliases imported by route modules
public_api_rate_limit = RateLimiter(requests_per_minute=60, burst=10)
login_rate_limit = RateLimiter(requests_per_minute=5, burst=3)
register_rate_limit = RateLimiter(requests_per_minute=3, burst=2)
otp_rate_limit = RateLimiter(requests_per_minute=3, burst=2)
search_rate_limit = RateLimiter(requests_per_minute=30, burst=5)


def check_rate_limit(limiter: RateLimiter) -> bool:
    """Check rate limit for current request"""
    return limiter.is_allowed(RateLimiter.get_client_key())
