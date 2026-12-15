"""POST /api/vehicle-remove {vehicleId} -> removes a vehicle that has no bookings."""
import json
import logging

import azure.functions as func

from shared import auth, db


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    token = auth.cookie_value(req)
    if not token:
        return _resp(401, {"error": "Please sign in."})
    try:
        vid = int(req.get_json().get("vehicleId"))
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_RemoveVehicle @TokenHash=%s, @VehicleId=%s", (auth.hash_token(token), vid))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("vehicle-remove failed")
        return _resp(500, {"error": "Something went wrong."})
    if not row or row[0] != 1:
        return _resp(409, {"error": "That vehicle has service history, so it can't be removed."})
    return _resp(200, {"ok": True})
