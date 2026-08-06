"""
Tests for response helper utilities
"""

from utils.response import success, error, paginated, get_pagination_params


def test_success_response(app):
    """Test success response format"""
    with app.test_request_context():
        resp, status = success({"key": "value"}, message="OK")
        data = resp.get_json()
        assert data["success"] is True
        assert data["data"]["key"] == "value"
        assert data["message"] == "OK"
        assert status == 200


def test_success_no_data(app):
    """Test success without data"""
    with app.test_request_context():
        resp, status = success()
        data = resp.get_json()
        assert data["success"] is True
        assert "data" not in data
        assert status == 200


def test_error_response(app):
    """Test error response format"""
    with app.test_request_context():
        resp, status = error("Something went wrong", 400)
        data = resp.get_json()
        assert data["success"] is False
        assert data["error"] == "Something went wrong"
        assert status == 400


def test_error_default_status(app):
    """Test error with default status code"""
    with app.test_request_context():
        resp, status = error("Server error")
        data = resp.get_json()
        assert data["success"] is False
        assert status == 500


def test_paginated_response(app):
    """Test paginated response format"""
    with app.test_request_context():
        items = [{"id": 1}, {"id": 2}]
        resp, status = paginated(items, 10, 1, 5, key="users")
        data = resp.get_json()
        assert data["success"] is True
        assert len(data["data"]["users"]) == 2
        assert data["data"]["total"] == 10
        assert data["data"]["page"] == 1
        assert data["data"]["per_page"] == 5
        assert data["data"]["total_pages"] == 2


def test_paginated_empty(app):
    """Test paginated response with empty items"""
    with app.test_request_context():
        resp, status = paginated([], 0, 1, 20)
        data = resp.get_json()
        assert data["success"] is True
        assert data["data"]["total"] == 0
        assert data["data"]["total_pages"] == 1
