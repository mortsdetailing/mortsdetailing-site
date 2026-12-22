"""GET /api/availability?package=<name>&date=YYYY-MM-DD -> open start times for that day."""
import json
import logging
from datetime import datetime

import azure.functions as func

from shared import db, schedule, weather, maintenance


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked()
    if _m:
        return _m
    package = (req.params.get("package") or "").strip()
    if package not in schedule.DURATION:
        return _resp(400, {"error": "Choose a package first."})
    size = (req.params.get("size") or "Sedan").strip()
    if size not in schedule.SIZES:
        return _resp(400, {"error": "Choose a vehicle size."})
    try:
        day = datetime.strptime(req.params.get("date") or "", "%Y-%m-%d").date()
    except ValueError:
        return _resp(400, {"error": "Choose a valid date."})
    if schedule.is_closed(day):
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
    all_slots = schedule.slots(package, day, busy, size=size)
    # was any otherwise-open time lost to the forecast? (only then do we mention weather)
    no_weather = {s for s, ok in schedule.slots(package, day, busy, too_cold=lambda _s: False, size=size) if ok}
    weather_hit = any(s in no_weather and not ok for s, ok in all_slots)
    return _resp(200, {"closed": False, "weather": weather_hit, "slots": [
        {"time": s.strftime("%H:%M"), "label": schedule.label(s), "available": ok} for s, ok in all_slots]})
