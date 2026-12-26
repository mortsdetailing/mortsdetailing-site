"""POST /api/login-verify {email, code} -> sets the session cookie."""
import json
import logging
import re

import azure.functions as func

from shared import auth, db, maintenance

CODE_RE = re.compile(r"^\d{6}$")


def _resp(status, body, headers=None):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json", headers=headers or {})


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked(req, allow_admin=True)
    if _m:
        return _m
    try:
        d = req.get_json()
        email = str(d.get("email", "")).strip().lower()[:254]
        code = str(d.get("code", "")).strip()
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    bad = {"error": "That code didn't work. Check it and try again, or request a new one."}
    if not CODE_RE.match(code) or "@" not in email:
        return _resp(400, bad)

    token = auth.new_token()
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "EXEC dbo.usp_VerifyLoginCode @Email=%s, @CodeHash=%s, @TokenHash=%s, @SessionDays=%s",
                (email, auth.hash_code(email, code), auth.hash_token(token), auth.SESSION_DAYS))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("login-verify failed")
        return _resp(500, {"error": "Something went wrong. Please try again."})
    if not row or not row[0]:
        return _resp(401, bad)
    return _resp(200, {"ok": True, "token": token})
