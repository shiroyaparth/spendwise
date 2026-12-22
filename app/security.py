from flask import Flask, request


def register_security(app: Flask) -> None:
    """Har response par basic security headers."""

    @app.after_request
    def add_security_headers(response):
        # Browser ko content-type guess karne se rokta hai
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # Dusri site is app ko iframe mein dikha ke clickjacking nahi kar sakti
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        # HSTS: browser ko yaad dilata hai ki sirf HTTPS use kare. Sirf HTTPS response par.
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response