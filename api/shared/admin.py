"""Owner-only Admin page helpers. Only emails listed in the ADMIN_EMAILS app setting (comma separated) can sign in."""
import os

from shared import auth, db


def admin_emails():
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}


def token_from(req):
    return (req.headers.get("x-admin") or "").strip()[:200]


def current_admin(req):
    """Admin email for a valid session whose email is still on the allowed list, else None."""
    token = token_from(req)
    if not token:
        return None
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute("EXEC dbo.usp_AdminCheck @TokenHash=%s", (auth.hash_token(token),))
        row = cur.fetchone()
    finally:
        conn.close()
    return row[0] if row and row[0].lower() in admin_emails() else None


def code_hash(email, code):
    return auth.hash_code("admin|" + email, code)
