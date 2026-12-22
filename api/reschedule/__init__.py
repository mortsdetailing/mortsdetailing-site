"""POST /api/reschedule  (signed-in customer, own upcoming booking)
  {action:"slots", bookingId, date:"YYYY-MM-DD"}                    -> open start times for that day (the booking's own time counts as free)
  {bookingId, slotDate:"YYYY-MM-DD", slotTime:"HH:MM", acceptFee?}  -> moves the booking
Same rule as cancelling: free up to CANCEL_CUTOFF_HOURS (default 24) before the appointment; inside that window a
CANCEL_FEE (default $50) applies and the customer must accept it first."""
import json
import logging
import os
from datetime import datetime, timedelta

import azure.functions as func

from shared import auth, db, mail, ownerlinks, schedule, maintenance


def _resp(status, body):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json")


def _size_from_notes(notes):
    if notes and notes.startswith("Vehicle size: "):
        size = notes[len("Vehicle size: "):].split(" | ")[0].strip()
        if size in schedule.SIZES:
            return size
    return "Sedan"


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
    except Exception:
        return _resp(400, {"error": "Invalid request."})
    try:
        cutoff = max(0, int(os.environ.get("CANCEL_CUTOFF_HOURS", "24")))
        fee = max(0, int(os.environ.get("CANCEL_FEE", "50")))
    except ValueError:
        cutoff, fee = 24, 50
    th = auth.hash_token(token)
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_GetRescheduleInfo @TokenHash=%s, @BookingId=%s", (th, bid))
            info = cur.fetchone()
            if not info:
                return _resp(404, {"error": "That booking can't be rescheduled online. Please call (385) 223-0877."})
            package, _is_mobile, notes, old_start, old_block_end = info[0], info[1], info[2], info[3], info[4]
            size = _size_from_notes(notes)
            if package not in schedule.DURATION:
                return _resp(400, {"error": "Please call (385) 223-0877 to change this booking."})

            if data.get("action") == "slots":
                try:
                    day = datetime.strptime(str(data.get("date")), "%Y-%m-%d").date()
                except ValueError:
                    return _resp(400, {"error": "Choose a valid date."})
                if schedule.is_closed(day):
                    return _resp(200, {"closed": True, "slots": []})
                busy = [b for b in schedule.load_busy(cur, day) if b != (old_start, old_block_end)]
                all_slots = schedule.slots(package, day, busy, size=size)
                no_weather = {s for s, ok in schedule.slots(package, day, busy, too_cold=lambda _s: False, size=size) if ok}
                weather_hit = any(s in no_weather and not ok for s, ok in all_slots)
                return _resp(200, {"closed": False, "weather": weather_hit, "slots": [
                    {"time": s.strftime("%H:%M"), "label": schedule.label(s), "available": ok and s != old_start}
                    for s, ok in all_slots]})

            try:
                new_start = datetime.strptime(f"{data.get('slotDate')} {data.get('slotTime')}", "%Y-%m-%d %H:%M")
            except ValueError:
                return _resp(400, {"error": "Please choose a date and an available time."})
            if new_start == old_start:
                return _resp(409, {"error": "That is already your appointment time. Please pick a different time.", "refresh": True})
            busy = [b for b in schedule.load_busy(cur, new_start.date()) if b != (old_start, old_block_end)]
            if new_start not in schedule.free_slots(package, new_start.date(), busy, size=size):
                return _resp(409, {"error": "Sorry, that time is no longer available. Please pick another.", "refresh": True})
            end = new_start + timedelta(minutes=schedule.DURATION[package] + schedule.SIZES[size][1])
            block_end = end + timedelta(minutes=schedule.buffer_for(package))
            accept = 1 if data.get("acceptFee") is True else 0
            cur.execute(
                "EXEC dbo.usp_RescheduleBooking @TokenHash=%s, @BookingId=%s, @NewStart=%s, @NewEnd=%s, @NewBlockEnd=%s, "
                "@NewTimeLabel=%s, @NowLocal=%s, @CutoffHours=%s, @AcceptFee=%s",
                (th, bid, new_start, end, block_end, schedule.label(new_start), schedule.now_local(), cutoff, accept))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("reschedule failed")
        return _resp(500, {"error": "We couldn't reschedule that. Please call (385) 223-0877."})

    result = row[0] if row else 0
    if result == 2:
        return _resp(409, {"needsFee": True, "fee": fee, "hours": cutoff,
                           "error": f"This appointment is within {cutoff} hours, so a ${fee} fee applies to changing it."})
    if result == 3:
        return _resp(409, {"error": "Sorry, that time was just taken. Please pick another.", "refresh": True})
    if result not in (1, 4):
        return _resp(404, {"error": "That booking can't be rescheduled online. Please call (385) 223-0877."})
    late = result == 4
    package, prev, name, email, phone = row[1], row[2], row[3], row[4], row[5]
    old_when = f"{prev:%A %B %d, %Y} at {schedule.label(prev)}" if prev else "unknown"
    new_when = f"{new_start:%A %B %d, %Y} at {schedule.label(new_start)}"
    try:  # an email problem must never undo a reschedule
        alert_text = "\n".join([f"Package: {package}", f"Was: {old_when}", f"Now: {new_when}", f"Name: {name}",
                                f"Phone: {phone or '-'}", f"Email: {email}", f"Booking id: {bid}",
                                "Status is back to Requested: please confirm the new time."]
                               + ([f"CHANGED INSIDE {cutoff} HOURS: ${fee} fee applies."] if late else []))
        mail.send_email(os.environ.get("ALERT_EMAIL", "booking@mortsdetailing.com"),
                        f"{'LATE ' if late else ''}Booking rescheduled: {package}",
                        alert_text + "\n" + "\n".join(ownerlinks.lines(bid)),
                        reply_to=email or None, sender=os.environ.get("BOOKING_SENDER") or None,
                        html=mail.html_from_text(alert_text, ownerlinks.buttons_html(bid)))
        if email:
            mail.send_email(email, "Your MortsDetailing appointment was rescheduled",
                            f"Hi {name.split()[0] if name else 'there'},\n\n"
                            f"We received your request to move your {package} appointment.\n\n"
                            f"New time: {new_when}\n(Was: {old_when})\n\n"
                            "We will contact you shortly to confirm the new time.\n\n"
                            + (f"Because this change was made within {cutoff} hours of your original appointment, a ${fee} fee applies. We will contact you about it.\n\n" if late else "")
                            + f"Cancellations and changes are free up to {cutoff} hours before your appointment. After that, a ${fee} fee applies.\n"
                            "Questions? Reply to this email or call (385) 223-0877.\n\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601",
                            reply_to="booking@mortsdetailing.com", sender=os.environ.get("BOOKING_SENDER") or None)
    except Exception:
        logging.exception("reschedule email failed")
    return _resp(200, {"ok": True, "when": new_when})
