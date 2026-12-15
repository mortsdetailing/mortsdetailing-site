"""GET /api/availability?package=<name>&date=YYYY-MM-DD -> open start times for that day."""
import json
import logging
from datetime import datetime

import azure.functions as func

from shared import db, schedule


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    package = (req.params.get("package") or "").strip()
    if package not in schedule.DURATION:
        return _resp(400, {"error": "Choose a package first."})
    try:
        day = datetime.strptime(req.params.get("date") or "", "%Y-%m-%d").date()
    except ValueError:
        return _resp(400, {"error": "Choose a valid date."})
    if day.weekday() not in schedule.HOURS:
        return _resp(200, {"closed": True, "slots": []})
    try:
        conn = db.connect()
        try:
            busy = schedule.load_busy(conn.cursor(), day)
        finally:
            conn.close()
    except Exception:
        logging.exception("availability failed")
        return _resp(500, {"error": "Could not load times. Please call (385) 223-0877."})
    slots = schedule.free_slots(package, day, busy)
    return _resp(200, {"closed": False, "slots": [{"time": s.strftime("%H:%M"), "label": schedule.label(s)} for s in slots]})
