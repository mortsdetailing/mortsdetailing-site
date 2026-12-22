"""Owner-only. GET /api/manage-bookings -> pending requests and upcoming/recent bookings.
POST /api/manage-bookings {bookingId, action: confirm|decline|complete} or {action: logout}. Needs the X-Admin header."""
import json
import logging
from datetime import timedelta

import azure.functions as func

from shared import admin, auth, bookingstatus, db, maintenance, schedule


def _resp(status, body):
    return func.HttpResponse(json.dumps(body, default=str), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        who = admin.current_admin(req)
    except Exception:
        logging.exception("admin check failed")
        return _resp(500, {"error": "Something went wrong."})
    if not who:
        return _resp(401, {"error": "Please sign in."})

    if req.method == "POST":
        try:
            d = req.get_json()
            action = str(d.get("action", ""))
        except Exception:
            return _resp(400, {"error": "Invalid request."})
        if action == "logout":
            if not admin.token_from(req):
                return _resp(200, {"ok": True})
            try:
                conn = db.connect()
                try:
                    cur = conn.cursor()
                    cur.execute("EXEC dbo.usp_AdminLogout @TokenHash=%s", (auth.hash_token(admin.token_from(req)),))
                    conn.commit()
                finally:
                    conn.close()
            except Exception:
                logging.exception("admin logout failed")
            return _resp(200, {"ok": True})
        if action == "maintenance":
            try:
                maintenance.set_state(bool(d.get("on")), str(d.get("message") or "").strip())
            except Exception:
                logging.exception("maintenance set failed")
                return _resp(500, {"error": "Could not change the site status."})
            on, msg = maintenance.state(force=True)
            return _resp(200, {"ok": True, "maintenance": on, "message": msg})
        if action not in bookingstatus.STATUS:
            return _resp(400, {"error": "Unknown action."})
        try:
            r = bookingstatus.change(int(d.get("bookingId")), action)
        except Exception:
            logging.exception("admin action failed")
            return _resp(500, {"error": "Could not update that booking."})
        if r["result"] not in (1, 2):
            return _resp(409, {"ok": False, "error": "The booking was not changed (it may already be cancelled or completed)."})
        return _resp(200, {"ok": True, "result": r["result"], "emailed": bool(r["email"])})

    try:
        conn = db.connect()
        try:
            cur = conn.cursor(as_dict=True)
            since = schedule.now_local() - timedelta(days=2)
            cur.execute("EXEC dbo.usp_AdminListBookings @SinceLocal=%s", (since,))
            rows = cur.fetchall()
        finally:
            conn.close()
    except Exception:
        logging.exception("admin list failed")
        return _resp(500, {"error": "Could not load bookings."})
    out = []
    for r in rows:
        n = r.get("Notes") or ""
        size = n[len("Vehicle size: "):].split(" | ")[0] if n.startswith("Vehicle size: ") else ""
        r["Size"] = size
        r["Vehicle"] = " ".join(str(x) for x in (r.get("ModelYear"), r.get("Make"), r.get("Model")) if x)
        r["When"] = f"{r['StartAt']:%a %b %d}, {schedule.label(r['StartAt'])}" if r.get("StartAt") else ""
        r["StartISO"] = r["StartAt"].isoformat() if r.get("StartAt") else ""
        out.append(r)
    m_on, m_msg = maintenance.state(force=True)
    return _resp(200, {"admin": who, "now": schedule.now_local().isoformat(), "bookings": out, "maintenance": m_on, "message": m_msg})
