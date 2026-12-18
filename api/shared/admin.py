"""Owner-only Admin page helpers. Only emails listed in the ADMIN_EMAILS app setting (comma separated) can sign in."""
import os

from shared import auth, db


def admin_emails():
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}


def token_from(req):
    return (req.headers.get("x-admin") or "").strip()[:200]


def current_admin(req):
    """Admin email, or None. Accepts the Admin page's own sign-in (X-Admin) or a normal customer sign-in (X-Session)
    whose email is on the allowed list. Always re-checked against ADMIN_EMAILS."""
    allowed = admin_emails()
    token = token_from(req)
    conn = db.connect()
    try:
        cur = conn.cursor()
        if token:
            cur.execute("EXEC dbo.usp_AdminCheck @TokenHash=%s", (auth.hash_token(token),))
            row = cur.fetchone()
            if row and row[0] and row[0].lower() in allowed:
                return row[0]
        cust = auth.cookie_value(req)
        if cust:
            cur.execute("EXEC dbo.usp_GetAccount @TokenHash=%s", (auth.hash_token(cust),))
            row = cur.fetchone()  # first result set: the customer (CustomerId, FullName, Email, ...)
            if row and len(row) > 2 and str(row[2]).strip().lower() in allowed:
                return str(row[2]).strip().lower()
    finally:
        conn.close()
    return None


def code_hash(email, code):
    return auth.hash_code("admin|" + email, code)
