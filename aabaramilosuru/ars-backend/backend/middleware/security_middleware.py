"""
ARS Nepal - Security Middleware
Adds security headers and additional protection to Flask responses
"""

from flask import request, jsonify


class SecurityHeadersMiddleware:
    """Adds security headers to all responses"""

    @staticmethod
    def add_security_headers(response):
        """Add security headers to every response"""
        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Enable XSS filter in older browsers
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Permissions policy (restrict browser features)
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(), usb=(), magnetometer=(), accelerometer=()"
        )

        # HSTS (only in production)
        from flask import current_app
        if not current_app.debug:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # Content Security Policy
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "img-src 'self' data: blob: https: http:; "
            "font-src 'self' https://fonts.gstatic.com; "
            "media-src 'self' blob: https: http:; "
            "connect-src 'self' https: http: ws: wss:; "
            "frame-src 'self'; "
            "object-src 'none'"
        )

        return response


def setup_security_middleware(app):
    """Register security middleware on the Flask app"""
    security = SecurityHeadersMiddleware()

    @app.after_request
    def apply_security_headers(response):
        return security.add_security_headers(response)

    @app.before_request
    def block_suspicious_requests():
        """Block common malicious patterns before they reach routes"""
        # Block requests with null bytes
        if request.path and '\x00' in request.path:
            return jsonify({"error": "Bad request"}), 400

        # Block directory traversal attempts
        if '..' in (request.path or '') and any(
            pattern in request.path
            for pattern in ['../', '..\\', '%2e%2e']
        ):
            return jsonify({"error": "Bad request"}), 400

        # Limit request body size for non-upload endpoints
        content_length = request.content_length or 0
        if not request.path.startswith('/api/upload'):
            if content_length > 10 * 1024 * 1024:  # 10MB limit for non-upload routes
                return jsonify({"error": "Request too large"}), 413
