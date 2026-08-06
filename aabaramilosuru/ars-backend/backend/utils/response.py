"""Centralized API response helpers"""
from flask import jsonify, request
from functools import wraps


def success(data=None, message=None, status=200):
    """Return a success JSON response"""
    body = {"success": True}
    if data is not None:
        body["data"] = data
    if message:
        body["message"] = message
    return jsonify(body), status


def error(message="Something went wrong", status=500):
    """Return an error JSON response"""
    return jsonify({"success": False, "error": message}), status


def paginated(items, total, page, per_page, key="items"):
    """Return a paginated success response"""
    total_pages = (total + per_page - 1) // per_page if total > 0 else 1
    return success({
        key: items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    })


def get_pagination_params(default_per_page=20):
    """Extract pagination params from request args"""
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", default_per_page, type=int)
    offset = (page - 1) * per_page
    return page, per_page, offset


def handle_errors(f):
    """Decorator that wraps route in try/except and returns error response"""
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            return error(str(e))
    return decorated
