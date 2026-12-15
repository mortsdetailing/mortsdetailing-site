"""POST /api/vehicle-add -> saves a vehicle to the signed-in customer's account."""
import json
import logging

import azure.functions as func

from shared import auth, db
from shared.vin import VIN_RE, _clean, decode_vin


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    token = auth.cookie_value(req)
    if not token:
        return _resp(401, {"error": "Please sign in."})
    try:
        data = req.get_json()
    except ValueError:
        return _resp(400, {"error": "Invalid request."})
    if not isinstance(data, dict):
        return _resp(400, {"error": "Invalid request."})

    vin = _clean(data.get("vin"), 17).upper()
    year, make, model = (_clean(data.get("vehicleYear"), 4), _clean(data.get("vehicleMake"), 60),
                         _clean(data.get("vehicleModel"), 80))
    errors = {}
    if vin:
        if not VIN_RE.match(vin):
            errors["vin"] = "A VIN is 17 letters and numbers (no I, O or Q)."
    else:
        if not (year.isdigit() and 1950 <= int(year) <= 2100):
            errors["vehicleYear"] = "Enter the year, or enter your VIN."
        if len(make) < 2:
            errors["vehicleMake"] = "Enter the make, or enter your VIN."
        if len(model) < 1:
            errors["vehicleModel"] = "Enter the model, or enter your VIN."
    if errors:
        return _resp(400, {"error": "Please fix the highlighted fields.", "fields": errors})

    veh = decode_vin(vin) if vin else {"year": int(year), "make": make, "model": model}
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "EXEC dbo.usp_AddVehicle @TokenHash=%s, @Vin=%s, @ModelYear=%s, @Make=%s, @Model=%s, @Trim=%s, "
                "@BodyClass=%s, @Engine=%s, @VinDecodeJson=%s, @HasCarbonCeramicBrakes=%s, "
                "@HasMatteOrSatinPaint=%s, @HasPpfOrWrap=%s, @HasExistingCeramic=%s",
                (auth.hash_token(token), vin or None, veh.get("year"), veh.get("make"), veh.get("model"),
                 veh.get("trim"), veh.get("body"), veh.get("engine"), veh.get("raw"),
                 int(bool(data.get("carbonCeramic"))), int(bool(data.get("matteOrSatin"))),
                 int(bool(data.get("ppfOrWrap"))), int(bool(data.get("existingCeramic")))))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("vehicle-add failed")
        return _resp(500, {"error": "We couldn't save that vehicle. Please try again."})
    if not row or not row[0]:
        return _resp(401, {"error": "Please sign in again."})
    return _resp(200, {"ok": True})
