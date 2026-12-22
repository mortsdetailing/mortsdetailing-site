"""POST /api/booking - validate a booking request, decode the VIN with NHTSA vPIC,
and save customer, vehicle and booking through the dbo.usp_CreateBooking procedure.

App settings (Azure portal > Static Web App > Environment variables):
  SQL_SERVER    e.g. mortsdetailing.database.windows.net
  SQL_DATABASE  MortsDetailing
  SQL_USER      web_app
  SQL_PASSWORD  (the web_app password; never put it in the repo)
"""
import json
import logging
import os
import re
import urllib.request
from datetime import datetime, timedelta

import azure.functions as func
import pymssql

from shared import auth, mail, ownerlinks, schedule, sms, maintenance
from shared.vin import decode_vin

PACKAGES = {
    "Interior - Standard", "Interior - Premium", "Interior - Executive",
    "Exterior - Standard", "Exterior - Premium", "Exterior - Executive",
    "Protection - Ceramic Coating Consumer", "Protection - Ceramic Coating Professional",
    "Protection - Paint Correction",
    "Add-on - Headlight Restoration", "Add-on - Engine Bay Cleaning", "Add-on - Faded Trim Restoration", "Add-on - Exhaust Tip Polishing", "Add-on - Hard Water Spot Removal",
    "Mobile Interior - Standard", "Mobile Interior - Premium", "Mobile Interior - Executive",
    "Mobile Exterior - Standard", "Mobile Exterior - Premium", "Mobile Exterior - Executive",
}
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")          # VINs never use I, O or Q
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
NHTSA_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json"


def _json(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def _clean(value, limit):
    value = ("" if value is None else str(value)).strip()
    return value[:limit]


def _account(token):
    """The signed-in customer for this session token, or None."""
    try:
        conn = pymssql.connect(
            server=os.environ["SQL_SERVER"], user=os.environ["SQL_USER"],
            password=os.environ["SQL_PASSWORD"], database=os.environ["SQL_DATABASE"],
            login_timeout=20, timeout=20)
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_GetAccount @TokenHash=%s", (auth.hash_token(token),))
            row = cur.fetchone()  # CustomerId, FullName, Email, Phone
        finally:
            conn.close()
        return {"name": row[1] or "", "email": row[2], "phone": row[3] or ""} if row and row[0] else None
    except Exception:
        logging.warning("account lookup failed", exc_info=True)
        return None


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked()
    if _m:
        return _m
    try:
        data = req.get_json()
    except ValueError:
        return _json(400, {"error": "Invalid request."})
    if not isinstance(data, dict):
        return _json(400, {"error": "Invalid request."})

    # Honeypot: real visitors never fill this hidden field, bots usually do.
    if data.get("website"):
        return _json(200, {"ok": True})

    name = _clean(data.get("fullName"), 150)
    email = _clean(data.get("email"), 254).lower()
    phone = _clean(data.get("phone"), 30)
    vin = _clean(data.get("vin"), 17).upper()
    package = _clean(data.get("package"), 120)
    is_mobile = bool(data.get("isMobile")) or package.startswith("Mobile")
    address = _clean(data.get("address"), 300)
    notes = _clean(data.get("notes"), 1000)
    size = _clean(data.get("vehicleSize"), 40) or "Sedan"

    token = auth.cookie_value(req)
    if token:  # signed in: the booking belongs to that account, whatever the form says
        acct = _account(token)
        if acct:
            email = acct["email"]
            name = name or acct["name"]
            phone = phone or acct["phone"]

    errors = {}
    if len(name) < 2:
        errors["fullName"] = "Please enter your name."
    if not EMAIL_RE.match(email):
        errors["email"] = "Please enter a valid email."
    if len(re.sub(r"\D", "", phone)) < 10:
        errors["phone"] = "Please enter a phone number with area code."
    v_year = _clean(data.get("vehicleYear"), 4)
    v_make = _clean(data.get("vehicleMake"), 60)
    v_model = _clean(data.get("vehicleModel"), 80)
    if vin:
        if not VIN_RE.match(vin):
            errors["vin"] = "A VIN is 17 letters and numbers (no I, O or Q)."
    else:
        if not (v_year.isdigit() and 1950 <= int(v_year) <= 2100):
            errors["vehicleYear"] = "Enter the year, or enter your VIN."
        if len(v_make) < 2:
            errors["vehicleMake"] = "Enter the make, or enter your VIN."
        if len(v_model) < 1:
            errors["vehicleModel"] = "Enter the model, or enter your VIN."
    if size not in schedule.SIZES:
        errors["vehicleSize"] = "Please choose your vehicle size."
    if package not in PACKAGES:
        errors["package"] = "Please choose a package."
    if is_mobile and len(address) < 8:
        errors["address"] = "Please enter the address for mobile service."

    start = None
    try:
        start = datetime.strptime(f"{data.get('slotDate')} {data.get('slotTime')}", "%Y-%m-%d %H:%M")
    except ValueError:
        errors["slot"] = "Please choose a date and an available time."
    if errors:
        return _json(400, {"error": "Please fix the highlighted fields.", "fields": errors})

    if vin:
        veh = decode_vin(vin)
    else:  # no VIN: use exactly what the customer typed
        veh = {"year": int(v_year), "make": v_make, "model": v_model}

    extra = schedule.SIZES.get(size, (0, 0))[1]
    end = start + timedelta(minutes=schedule.DURATION[package] + extra)
    notes = f"Vehicle size: {size}" + (f" | {notes}" if notes else "")
    block_end = end + timedelta(minutes=schedule.buffer_for(package))
    pref_date, time_pref = start.date(), schedule.label(start)

    try:
        conn = pymssql.connect(
            server=os.environ["SQL_SERVER"], user=os.environ["SQL_USER"],
            password=os.environ["SQL_PASSWORD"], database=os.environ["SQL_DATABASE"],
            login_timeout=20, timeout=20,
        )
        try:
            cur = conn.cursor()
            if start not in schedule.free_slots(package, start.date(), schedule.load_busy(cur, start.date()), size=size):
                return _json(409, {"error": "Sorry, that time is no longer available. Please pick another.",
                                   "fields": {"slot": "That time was just taken."}, "refresh": True})
            cur.execute(
                "EXEC dbo.usp_CreateBooking "
                "@FullName=%s, @Email=%s, @Phone=%s, @Vin=%s, @ModelYear=%s, @Make=%s, @Model=%s, "
                "@Trim=%s, @BodyClass=%s, @Engine=%s, @VinDecodeJson=%s, "
                "@HasCarbonCeramicBrakes=%s, @HasMatteOrSatinPaint=%s, @HasPpfOrWrap=%s, "
                "@HasExistingCeramic=%s, @PackageName=%s, @IsMobile=%s, @ServiceAddress=%s, "
                "@PreferredDate=%s, @PreferredTime=%s, @Notes=%s, @StartAt=%s, @EndAt=%s, @BlockEnd=%s",
                (
                    name, email, phone or None,
                    vin or None, veh.get("year"), veh.get("make"), veh.get("model"), veh.get("trim"),
                    veh.get("body"), veh.get("engine"), veh.get("raw"),
                    int(bool(data.get("carbonCeramic"))), int(bool(data.get("matteOrSatin"))),
                    int(bool(data.get("ppfOrWrap"))), int(bool(data.get("existingCeramic"))),
                    package, int(is_mobile), address or None, pref_date, time_pref, notes or None,
                    start, end, block_end,
                ),
            )
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:
        if "SLOT_TAKEN" in str(exc):
            return _json(409, {"error": "Sorry, that time was just taken. Please pick another.",
                               "fields": {"slot": "That time was just taken."}, "refresh": True})
        logging.exception("Booking save failed")
        return _json(500, {"error": "We couldn't save your request. Please call (385) 223-0877."})

    vehicle = " ".join(str(x) for x in (veh.get("year"), veh.get("make"), veh.get("model")) if x)
    try:  # an email problem must never lose a saved booking
        flags = [label for key, label in (
            ("carbonCeramic", "CARBON CERAMIC BRAKES"), ("matteOrSatin", "matte/satin paint"),
            ("ppfOrWrap", "PPF/wrap"), ("existingCeramic", "existing ceramic")) if data.get(key)]
        bid_new = row[0] if row else None
        alert_text = "\n".join([
                f"Package: {package}", f"Vehicle size: {size}", f"Name: {name}", f"Phone: {phone}", f"Email: {email}",
                f"Vehicle: {vehicle or 'not decoded'}" + (f" ({veh.get('trim')})" if veh.get("trim") else ""),
                f"VIN: {vin or 'not given'}", f"Engine: {veh.get('engine') or '-'}",
                f"Equipment: {', '.join(flags) or 'none checked'}",
                f"Appointment: {start:%A %B %d, %Y} at {time_pref} (ends {schedule.label(end)})", f"Mobile address: {address or '-'}",
                f"Notes: {notes or '-'}", f"Booking id: {bid_new if bid_new else '?'}"])
        mail.send_email(
            os.environ.get("ALERT_EMAIL", "booking@mortsdetailing.com"),
            f"New booking request: {package}",
            alert_text + "\n" + "\n".join(ownerlinks.lines(bid_new)),
            reply_to=email or None, sender=os.environ.get("BOOKING_SENDER") or None,
            html=mail.html_from_text(alert_text, ownerlinks.buttons_html(bid_new)))
    except Exception:
        logging.exception("alert email failed")
    try:  # confirmation email to the customer, sent from booking@ when BOOKING_SENDER is set
        if email:
            cutoff = os.environ.get("CANCEL_CUTOFF_HOURS", "24")
            fee = os.environ.get("CANCEL_FEE", "50")
            lines = [f"Hi {name.split()[0] if name else 'there'},", "",
                     "Thank you for booking with MortsDetailing. We received your request and will contact you shortly to confirm your appointment.", "",
                     f"Service: {package}", f"Vehicle: {vehicle or 'to be confirmed'} ({size})",
                     f"Requested time: {start:%A, %B %d, %Y} at {time_pref}"]
            if address:
                lines.append(f"Mobile service address: {address}")
            lines += ["", f"Cancellations are free up to {cutoff} hours before your appointment. After that, a ${fee} fee applies.",
                      "Questions or changes? Reply to this email or call (385) 223-0877.", "",
                      "MortsDetailing", "2898 West 880 North, Provo, Utah 84601", "mortsdetailing.com"]
            mail.send_email(email, "We received your MortsDetailing booking request", "\n".join(lines),
                            reply_to="booking@mortsdetailing.com",
                            sender=os.environ.get("BOOKING_SENDER") or None)
    except Exception:
        logging.exception("customer confirmation email failed")
    try:  # optional text message to the owner (only if SMS_FROM and SMS_TO are set)
        sms.send_owner_text(f"New MortsDetailing booking: {package} ({size}), {start:%a %b %d} {time_pref}. {name} {phone}")
    except Exception:
        logging.exception("text alert failed")
    return _json(200, {"ok": True, "bookingId": row[0] if row else None, "vehicle": vehicle or None})
