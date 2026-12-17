"""GET/POST /api/owner-action?a=confirm|decline&id=<booking>&s=<signature>
Links in the owner's alert email. GET only shows a page with a button (so email scanners that pre-open links
cannot change anything); POST does it, tells the customer, and shows the result."""
import html
import logging
import os

import azure.functions as func

from shared import auth, db, mail, schedule

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>MortsDetailing booking</title></head>
<body style="font-family:Arial,sans-serif;background:#f4f6fb;margin:0;padding:24px"><div style="max-width:460px;margin:30px auto;background:#fff;border-radius:12px;padding:26px;box-shadow:0 2px 12px #0001">
<h2 style="color:#0b1f4f;margin-top:0">{title}</h2>{body}</div></body></html>"""


def _page(title, body, status=200):
    return func.HttpResponse(PAGE.format(title=html.escape(title), body=body), status_code=status, mimetype="text/html")


def main(req: func.HttpRequest) -> func.HttpResponse:
    action = (req.params.get("a") or "").strip()
    sig = (req.params.get("s") or "").strip()
    try:
        bid = int(req.params.get("id") or "")
    except ValueError:
        return _page("Link problem", "<p>This link is not valid.</p>", 400)
    if action not in ("confirm", "decline") or not auth.check_action(action, bid, sig):
        return _page("Link problem", "<p>This link is not valid.</p>", 403)
    word = "Confirm" if action == "confirm" else "Decline"

    if req.method == "GET":
        color = "#1a7f37" if action == "confirm" else "#b42318"
        return _page(f"{word} booking #{bid}?",
                     f'<form method="post" action="/api/owner-action?a={action}&id={bid}&s={sig}">'
                     f'<p style="color:#44506f">{"The customer gets an email saying their time is confirmed." if action == "confirm" else "The booking is cancelled, the time opens up, and the customer is asked to pick another time."}</p>'
                     f'<button type="submit" style="font-size:18px;font-weight:700;padding:14px 28px;border:0;border-radius:8px;background:{color};color:#fff;cursor:pointer">{word} booking</button></form>')

    status = "Confirmed" if action == "confirm" else "Cancelled"
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_OwnerSetStatus @BookingId=%s, @NewStatus=%s", (bid, status))
            row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
    except Exception:
        logging.exception("owner action failed")
        return _page("Something went wrong", "<p>Could not update that booking. Please try again, or update it in the database.</p>", 500)

    result = row[0] if row else 0
    if result == 0:
        return _page("Nothing changed", "<p>That booking was not found, or it is already cancelled.</p>")
    if result == 2:
        return _page("Already done", f"<p>Booking #{bid} is already {status.lower()}.</p>")
    package, start, name, email = row[1], row[2], row[3], row[4]
    when = f"{start:%A, %B %d, %Y} at {schedule.label(start)}" if start else "your requested time"
    try:
        if email:
            first = name.split()[0] if name else "there"
            if action == "confirm":
                subject, text = "Your MortsDetailing appointment is confirmed", (
                    f"Hi {first},\n\nYour appointment is confirmed.\n\nService: {package}\nWhen: {when}\n\n"
                    "Cancellations and changes are free up to 24 hours before your appointment. After that, a $50 fee applies.\n"
                    "You can reschedule or cancel anytime from your account at mortsdetailing.com.\n"
                    "Questions? Reply to this email or call (385) 223-0877.\n\nSee you soon!\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601")
            else:
                subject, text = "About your MortsDetailing appointment request", (
                    f"Hi {first},\n\nThank you for your request. Unfortunately we are not able to do {package} on {when}.\n\n"
                    "Please choose another time at mortsdetailing.com/book, or call (385) 223-0877 and we will find a time that works. "
                    "No fee applies.\n\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601")
            mail.send_email(email, subject, text, reply_to="booking@mortsdetailing.com",
                            sender=os.environ.get("BOOKING_SENDER") or None)
    except Exception:
        logging.exception("customer email failed")
    msg = (f"<p>Booking #{bid} is <b>confirmed</b>. {html.escape(name or 'The customer')} was emailed.</p><p style='color:#44506f'>{html.escape(package)}<br>{html.escape(when)}</p>"
           if action == "confirm" else
           f"<p>Booking #{bid} was <b>declined</b> and the time is open again. {html.escape(name or 'The customer')} was emailed.</p>")
    return _page("Done", msg)
