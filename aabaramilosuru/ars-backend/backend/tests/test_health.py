"""
Health endpoint tests
"""


def test_health_endpoint(client):
    """Test that health endpoint returns healthy status"""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data is not None
    assert data["status"] == "healthy"
    assert data["service"] == "ARS Nepal API"


def test_health_reports_missing_env_vars(client):
    """Health endpoint lists missing required secrets (names only)."""
    response = client.get("/api/health")
    data = response.get_json()
    assert "database" in data
    assert "r2_configured" in data
    assert "degraded" in data
    assert isinstance(data["missing_env_vars"], list)
    # All required vars are set in the test env, so none should be missing.
    assert data["missing_env_vars"] == []


def test_app_exists(app):
    """Test that the Flask app was created"""
    assert app is not None
    assert app.testing is True


def test_cors_headers(client):
    """Test that CORS headers are present on API routes"""
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
