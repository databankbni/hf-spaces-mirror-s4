"""
pytest configuration and fixtures for ARS Nepal backend tests
"""

import pytest
import os
import sys

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Set test environment before any imports
os.environ["FLASK_ENV"] = "testing"
os.environ["JWT_SECRET_KEY"] = "test-secret-key"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_KEY"] = "test-key"
os.environ["SUPABASE_SERVICE_KEY"] = "test-service-key"
os.environ["SKIP_ENV_VALIDATION"] = "1"
os.environ["R2_ACCOUNT_ID"] = "test"
os.environ["R2_ACCESS_KEY"] = "test"
os.environ["R2_SECRET_KEY"] = "test"
os.environ["R2_ENDPOINT"] = "https://test.r2.com"
os.environ["R2_PUBLIC_URL"] = "https://test.public.com"


@pytest.fixture
def app():
    """Create Flask app in testing mode"""
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///ars_nepal_test.db"
    return flask_app


@pytest.fixture
def client(app):
    """Create test client"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Create test CLI runner"""
    return app.test_cli_runner()
