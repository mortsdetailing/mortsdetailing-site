import hashlib
import hmac
import os
import secrets

COOKIE = "morts_session"
SESSION_DAYS = 30


def _secret():
    return os.environ["AUTH_SECRET"].encode()


def new_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(email, code):
    return hmac.new(_secret(), f"{email}|{code}".encode(), hashlib.sha256).hexdigest()


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def cookie_value(req):
    """Session token from the X-Session header (what the site sends), else the cookie.
    Static Web Apps drops Set-Cookie from managed functions, so the page keeps the token itself."""
    hdr = (req.headers.get("x-session") or "").strip()
    if hdr:
        return hdr[:200]
    for part in (req.headers.get("cookie") or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE:
            return v
    return None


def set_cookie_header(token):
    return (f"{COOKIE}={token}; Max-Age={SESSION_DAYS * 86400}; Path=/; "
            "HttpOnly; Secure; SameSite=Lax")


def clear_cookie_header():
    return f"{COOKIE}=; Max-Age=0; Path=/; HttpOnly; Secure; SameSite=Lax"


def sign_action(action, booking_id):
    """Signature for the owner's one-tap Confirm/Decline links (cannot be guessed without AUTH_SECRET)."""
    return hmac.new(_secret(), f"owner|{action}|{int(booking_id)}".encode(), hashlib.sha256).hexdigest()[:32]


def check_action(action, booking_id, sig):
    try:
        return hmac.compare_digest(sign_action(action, booking_id), str(sig or ""))
    except Exception:
        return False
