"""
Rate limiter tests
"""

import time

import pytest

from utils import rate_limiter
from utils.rate_limiter import RateLimiter


@pytest.fixture
def app():
    """Fresh app for route-registration tests (conftest app already served requests)."""
    from flask import Flask

    app = Flask(__name__)
    app.config["TESTING"] = True
    return app


@pytest.fixture(autouse=True)
def _clear_rate_store():
    """Clear the shared in-memory store before each test."""
    rate_limiter._rate_store.clear()
    yield
    rate_limiter._rate_store.clear()


def test_is_allowed_within_limits():
    limiter = RateLimiter(requests_per_minute=5, burst=10)
    for _ in range(5):
        assert limiter.is_allowed("test-key") is True


def test_sustained_limit_blocked():
    limiter = RateLimiter(requests_per_minute=3, burst=10)
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is False


def test_burst_limit_blocked_before_sustained():
    limiter = RateLimiter(requests_per_minute=100, burst=2)
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is False


def test_window_slides_after_timeout():
    limiter = RateLimiter(requests_per_minute=1, burst=10)
    assert limiter.is_allowed("key") is True
    assert limiter.is_allowed("key") is False

    # Simulate the window sliding past the record
    now = time.time()
    rate_limiter._rate_store["key"] = [now - 61]
    assert limiter.is_allowed("key") is True


def test_keys_are_isolated():
    limiter = RateLimiter(requests_per_minute=1, burst=10)
    assert limiter.is_allowed("a") is True
    assert limiter.is_allowed("b") is True
    assert limiter.is_allowed("a") is False
    assert limiter.is_allowed("b") is False


def test_decorator_blocks_with_429(app):
    from flask import jsonify

    limiter = RateLimiter(requests_per_minute=1, burst=10)

    @app.get("/rate-test")
    @limiter
    def rate_limited_route():
        return jsonify({"message": "ok"})

    client = app.test_client()
    first = client.get("/rate-test")
    second = client.get("/rate-test")
    assert first.status_code == 200
    assert second.status_code == 429


def test_rate_limit_factory(app):
    from utils.rate_limiter import rate_limit

    @rate_limit(requests_per_minute=1, burst=10)
    def dummy_view():
        return "ok"

    client = app.test_client()
    app.add_url_rule("/factory-test", "factory_test", dummy_view)
    assert client.get("/factory-test").status_code == 200
    assert client.get("/factory-test").status_code == 429
