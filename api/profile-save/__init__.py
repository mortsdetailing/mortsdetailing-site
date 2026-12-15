"""POST /api/profile-save {fullName, phone, address} -> updates the signed-in customer's saved information."""
import json
import logging
import re

import azure.functions as func

from shared import auth, db
from shared.vin import _clean


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    token = auth.cookie_value(req)
    if not token:
        return _resp(401, {"error": "Please sign in."})
    try:
        d = req.get_json()
        if not isinstance(d, dict):
            raise ValueError
    except ValueError:
        return _resp(400, {"error": "Invalid request."})
    name, phone, addr = _clean(d.get("fullName"), 150), _clean(d.get("phone"), 30), _clean(d.get("address"), 300)
    errors = {}
    if len(name) < 2:
        errors["fullName"] = "Please enter your name."
    if phone and len(re.sub(r"\D", "", phone)) < 10:
        errors["phone"] = "Enter a 10-digit phone number."
    if errors:
        return _resp(400, {"error": "Please fix the highlighted fields.", "fields": errors})
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_UpdateProfile @TokenHash=%s, @FullName=%s, @Phone=%s, @ServiceAddress=%s",
                        (auth.hash_token(token), name, phone or None, addr or None))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("profile-save failed")
        return _resp(500, {"error": "We couldn't save that. Please try again."})
    if not row or not row[0]:
        return _resp(401, {"error": "Please sign in again."})
    return _resp(200, {"ok": True})
