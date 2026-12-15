"""POST /api/set-password {email, code, password} -> sets (or resets) the password after the emailed code."""
import json
import logging
import re

import azure.functions as func

from shared import auth, db, password

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        d = req.get_json()
        email = str(d.get("email", "")).strip().lower()[:254]
        code = str(d.get("code", "")).strip()
        pw = str(d.get("password", ""))
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    if not EMAIL_RE.match(email) or not re.match(r"^\d{6}$", code):
        return _resp(400, {"error": "That code didn't work. Check it and try again, or request a new one."})
    err = password.strength_error(pw, email)
    if err:
        return _resp(400, {"error": err})
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_SetPassword @Email=%s, @CodeHash=%s, @PasswordHash=%s",
                        (email, auth.hash_code(email, code), password.hash_password(pw)))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("set-password failed")
        return _resp(500, {"error": "Something went wrong. Please try again."})
    if not row or not row[0]:
        return _resp(401, {"error": "That code didn't work. Check it and try again, or request a new one."})
    return _resp(200, {"ok": True})
