"""POST /api/login-request {email} -> emails a 6-digit code (creates the account if the email is new).
Always answers the same way so the form can't be used to discover customers."""
import json
import logging
import re

import azure.functions as func

from shared import auth, db, mail, maintenance

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
SAME = {"ok": True, "message": "A sign-in code is on its way."}


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked(req, allow_admin=True)
    if _m:
        return _m
    try:
        email = str(req.get_json().get("email", "")).strip().lower()[:254]
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    if not EMAIL_RE.match(email):
        return _resp(400, {"error": "Please enter a valid email."})

    code = auth.new_code()
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_RequestLoginCode @Email=%s, @CodeHash=%s, @ExpiresMinutes=%s",
                        (email, auth.hash_code(email, code), 10))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        if row and row[0]:  # customer exists and wasn't rate limited
            mail.send_email(
                email, "Your MortsDetailing verification code",
                f"Your verification code is {code}\n\nUse it to create or reset your password. It expires in 10 minutes. "
                "If you didn't ask for this, you can ignore this email.")
    except Exception:
        logging.exception("login-request failed")
    return _resp(200, SAME)
