"""Process-wide rate limiter (evenly-spaced), thread-safe.

All PubMed/NCBI traffic from every user session shares ONE outbound IP (the
Space). NCBI blocks IPs that exceed the per-second cap, so we serialize Entrez
calls to a safe rate here rather than letting concurrent requests spike past it.
"""
import threading
import time


class RateLimiter:
    """Allow at most `rate_per_sec` calls, spaced evenly across all threads."""

    def __init__(self, rate_per_sec):
        self.min_interval = 1.0 / max(rate_per_sec, 0.1)
        self._lock = threading.Lock()
        self._next = time.monotonic()

    def wait(self):
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            self._next = start + self.min_interval
        delay = start - now
        if delay > 0:
            time.sleep(delay)
