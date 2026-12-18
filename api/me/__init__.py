"""GET /api/me -> the signed-in customer's vehicles and bookings."""
import json
import logging

import azure.functions as func

from shared import admin, auth, db


def _resp(status, body):
    return func.HttpResponse(json.dumps(body, default=str), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    token = auth.cookie_value(req)
    if not token:
        return _resp(401, {"error": "Not signed in."})
    try:
        conn = db.connect()
        try:
            cur = conn.cursor(as_dict=True)
            cur.execute("EXEC dbo.usp_GetAccount @TokenHash=%s", (auth.hash_token(token),))
            customer = cur.fetchall()
            if not customer:
                return _resp(401, {"error": "Not signed in."})
            cur.nextset()
            vehicles = cur.fetchall()
            cur.nextset()
            bookings = cur.fetchall()
        finally:
            conn.close()
    except Exception:
        logging.exception("me failed")
        return _resp(500, {"error": "Something went wrong."})
    is_admin = str(customer[0].get("Email") or "").strip().lower() in admin.admin_emails()
    return _resp(200, {"customer": customer[0], "vehicles": vehicles, "bookings": bookings, "isAdmin": is_admin})
