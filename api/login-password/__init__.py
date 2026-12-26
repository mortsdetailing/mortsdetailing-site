"""POST /api/login-password {email, password} -> step 1 of sign-in. If the password is right, a 6-digit
code is emailed; the session only starts when /api/login-verify gets that code."""
import json
import logging
import re
from datetime import datetime

import azure.functions as func

from shared import auth, db, mail, password, maintenance

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
BAD = {"error": "Incorrect email or password. New here, or forgot your password? Use the link below."}


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked(req, allow_admin=True)
    if _m:
        return _m
    try:
        d = req.get_json()
        email = str(d.get("email", "")).strip().lower()[:254]
        pw = str(d.get("password", ""))[:128]
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    if not EMAIL_RE.match(email) or not pw:
        return _resp(400, {"error": "Enter your email and password."})

    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_GetPasswordInfo @Email=%s", (email,))
            row = cur.fetchone()  # CustomerId, PasswordHash, FailedLogins, LockedUntil
            if not row or not row[1]:
                password.dummy_verify(pw)
                return _resp(401, BAD)
            cid, stored, _, locked = row
            if locked and locked > datetime.utcnow():
                password.dummy_verify(pw)
                return _resp(429, {"error": "Too many attempts. Please wait 15 minutes and try again."})
            ok = password.verify_password(pw, stored)
            cur.execute("EXEC dbo.usp_RecordLoginResult @CustomerId=%s, @Success=%s", (cid, int(ok)))
            conn.commit()
            if not ok:
                return _resp(401, BAD)
            code = auth.new_code()
            cur.execute("EXEC dbo.usp_IssueSigninCode @CustomerId=%s, @CodeHash=%s, @ExpiresMinutes=%s",
                        (cid, auth.hash_code(email, code), 10))
            issued = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        if not issued or not issued[0]:
            return _resp(429, {"error": "Too many codes requested. Please wait a few minutes."})
        mail.send_email(email, "Your MortsDetailing sign-in code",
                        f"Your sign-in code is {code}\n\nIt expires in 10 minutes. If you didn't try to sign in, "
                        "someone may know your password: please reset it at mortsdetailing.com/account.")
    except Exception:
        logging.exception("login-password failed")
        return _resp(500, {"error": "Something went wrong. Please try again."})
    return _resp(200, {"ok": True})
