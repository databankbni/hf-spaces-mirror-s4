"""
Security middleware tests
"""


def test_security_headers_present(client):
    """All responses carry the expected security headers."""
    response = client.get("/api/health")
    headers = response.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert headers.get("X-XSS-Protection") == "1; mode=block"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert headers.get("Permissions-Policy") is not None
    assert headers.get("Content-Security-Policy") is not None


def test_null_byte_requests_blocked(client):
    """Requests containing null bytes are rejected with 400."""
    response = client.get("/api/health\x00")
    assert response.status_code == 400


def test_directory_traversal_blocked(client):
    """Directory traversal patterns are rejected with 400."""
    response = client.get("/../etc/passwd")
    assert response.status_code == 400


def test_large_body_blocked_on_non_upload(client):
    """Bodies over 10MB are rejected on non-upload endpoints."""
    response = client.post(
        "/api/auth/login",
        data="x" * (10 * 1024 * 1024 + 1),
        content_type="application/octet-stream",
    )
    assert response.status_code == 413
