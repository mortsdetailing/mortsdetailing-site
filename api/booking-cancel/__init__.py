"""POST /api/booking-cancel {bookingId, acceptFee?} -> cancels the signed-in customer's own upcoming booking.
Free up to CANCEL_CUTOFF_HOURS (default 24) before the appointment; inside that window a CANCEL_FEE (default $50) applies."""
import json
import logging
import os

import azure.functions as func

from shared import auth, db, mail, schedule, maintenance


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def main(req: func.HttpRequest) -> func.HttpResponse:
    _m = maintenance.blocked()
    if _m:
        return _m
    token = auth.cookie_value(req)
    if not token:
        return _resp(401, {"error": "Please sign in."})
    try:
        data = req.get_json()
        bid = int(data.get("bookingId"))
        accept = 1 if data.get("acceptFee") is True else 0
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    try:
        cutoff = max(0, int(os.environ.get("CANCEL_CUTOFF_HOURS", "24")))
        fee = max(0, int(os.environ.get("CANCEL_FEE", "50")))
    except ValueError:
        cutoff, fee = 24, 50
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_CancelBooking @TokenHash=%s, @BookingId=%s, @NowLocal=%s, @CutoffHours=%s, @AcceptFee=%s",
                        (auth.hash_token(token), bid, schedule.now_local(), cutoff, accept))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("booking-cancel failed")
        return _resp(500, {"error": "We couldn't cancel that. Please call (385) 223-0877."})
    result = row[0] if row else 0
    if result == 2:
        return _resp(409, {"needsFee": True, "fee": fee, "hours": cutoff,
                           "error": f"This appointment is within {cutoff} hours, so a ${fee} cancellation fee applies."})
    if result not in (1, 4):
        return _resp(404, {"error": "That booking can't be cancelled."})
    package, start, name, email = row[1], row[2], row[3], row[4]
    late = result == 4
    when = f"{start:%A %B %d, %Y} at {schedule.label(start)}" if start else "date not set"
    try:  # an email problem must never undo a cancellation
        mail.send_email(os.environ.get("ALERT_EMAIL", "booking@mortsdetailing.com"),
                        f"{'LATE ' if late else ''}Booking cancelled: {package}",
                        "\n".join([f"Package: {package}", f"When: {when}", f"Name: {name}",
                                   f"Phone: {row[5] or '-'}", f"Email: {email}", f"Booking id: {bid}"]
                                  + ([f"CANCELLED INSIDE {cutoff} HOURS: ${fee} cancellation fee applies."] if late else [])),
                        sender=os.environ.get("BOOKING_SENDER") or None)
        if email:
            mail.send_email(email, "Your MortsDetailing booking was cancelled",
                            f"Hi {name},\n\nYour {package} appointment ({when}) has been cancelled.\n\n"
                            + (f"Because this was within {cutoff} hours of the appointment, a ${fee} cancellation fee applies. We will contact you about it.\n\n" if late else "")
                            + "You can book a new time anytime at https://www.mortsdetailing.com/book\n\nMortsDetailing\n(385) 223-0877",
                            reply_to="booking@mortsdetailing.com", sender=os.environ.get("BOOKING_SENDER") or None)
    except Exception:
        logging.exception("cancel email failed")
    return _resp(200, {"ok": True})
