"""POST /api/manage-login  {email}        -> emails a sign-in code (only if the email is in ADMIN_EMAILS)
   POST /api/manage-login  {email, code}  -> {token} for the Admin page. Always answers the same on step 1."""
import json
import logging
import re

import azure.functions as func

from shared import admin, auth, db, mail

CODE_RE = re.compile(r"^\d{6}$")


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        d = req.get_json()
        email = str(d.get("email", "")).strip().lower()[:254]
        code = str(d.get("code", "")).strip()
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    if "@" not in email:
        return _resp(400, {"error": "Enter your email."})

    if not code:
        allowed = admin.admin_emails()
        if not allowed:
            return _resp(500, {"error": "Sign-in is not set up: the ADMIN_EMAILS setting is empty."})
        if email in allowed:
            new = auth.new_code()
            try:
                conn = db.connect()
                try:
                    cur = conn.cursor()
                    cur.execute("EXEC dbo.usp_AdminRequestCode @Email=%s, @CodeHash=%s, @ExpiresMinutes=10",
                                (email, admin.code_hash(email, new)))
                    row = cur.fetchone()
                    conn.commit()
                finally:
                    conn.close()
            except Exception as e:
                logging.exception("admin code request failed (database)")
                return _resp(502, {"error": "Could not save the sign-in code (database): " + type(e).__name__ + ": " + str(e)[:160]})
            if not (row and row[0]):
                return _resp(429, {"error": "A code was just sent. Wait 30 seconds, then request a new one."})
            try:
                mail.send_email(email, "MortsDetailing admin sign-in code",
                                f"Your admin sign-in code is {new}\n\nIt expires in 10 minutes. If you did not ask for it, ignore this email.")
            except Exception as e:
                logging.exception("admin code request failed (email)")
                return _resp(502, {"error": "Could not send the email: " + type(e).__name__ + ": " + str(e)[:200]})
        return _resp(200, {"ok": True, "message": "If that email is allowed, a code is on its way."})

    bad = {"error": "That code didn't work. Request a new one and try again."}
    if email not in admin.admin_emails() or not CODE_RE.match(code):
        return _resp(401, bad)
    token = auth.new_token()
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_AdminVerifyCode @Email=%s, @CodeHash=%s, @TokenHash=%s, @SessionHours=12",
                        (email, admin.code_hash(email, code), auth.hash_token(token)))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("admin verify failed")
        return _resp(500, {"error": "Something went wrong. Please try again."})
    if not row or not row[0]:
        return _resp(401, bad)
    return _resp(200, {"ok": True, "token": token})
