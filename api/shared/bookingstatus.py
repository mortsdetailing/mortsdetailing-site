"""Confirm / decline / complete a booking and email the customer. Used by the owner's email links and the Admin page."""
import logging
import os

from shared import db, mail, schedule

STATUS = {"confirm": "Confirmed", "decline": "Cancelled", "complete": "Completed"}


def change(booking_id, action):
    """Returns dict: result (0 none, 1 changed, 2 already), package, when, name, email."""
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute("EXEC dbo.usp_OwnerSetStatus @BookingId=%s, @NewStatus=%s", (booking_id, STATUS[action]))
        row = cur.fetchone()
        conn.commit()
    finally:
        conn.close()
    out = {"result": row[0] if row else 0, "package": None, "when": None, "name": None, "email": None}
    if not row or row[0] != 1:
        return out
    package, start, name, email = row[1], row[2], row[3], row[4]
    when = f"{start:%A, %B %d, %Y} at {schedule.label(start)}" if start else "your requested time"
    out.update(package=package, when=when, name=name, email=email)
    if not email:
        return out
    try:
        first = name.split()[0] if name else "there"
        if action == "confirm":
            subject, text = "Your MortsDetailing appointment is confirmed", (
                f"Hi {first},\n\nYour appointment is confirmed.\n\nService: {package}\nWhen: {when}\n\n"
                "Cancellations and changes are free up to 24 hours before your appointment. After that, a $50 fee applies.\n"
                "You can reschedule or cancel anytime from your account at mortsdetailing.com.\n"
                "Questions? Reply to this email or call (385) 223-0877.\n\nSee you soon!\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601")
        elif action == "complete":
            place = os.environ.get("GOOGLE_PLACE_ID", "").strip()
            review = (f"\nIf you have a moment, a Google review helps a small business like ours more than you know:\n"
                      f"https://search.google.com/local/writereview?placeid={place}\n") if place else ""
            subject, text = "Thank you for choosing MortsDetailing", (
                f"Hi {first},\n\nThank you for your business! It was a pleasure detailing your vehicle ({package}).\n"
                "If anything is not perfect, reply to this email or call (385) 223-0877 and we will make it right.\n"
                f"{review}\n"
                "Ready for your next detail? Book anytime at mortsdetailing.com/book. Our maintenance plans save 10-15% on regular visits: mortsdetailing.com/plans\n\n"
                "Thank you again,\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601")
        else:
            subject, text = "About your MortsDetailing appointment request", (
                f"Hi {first},\n\nThank you for your request. Unfortunately we are not able to do {package} on {when}.\n\n"
                "Please choose another time at mortsdetailing.com/book, or call (385) 223-0877 and we will find a time that works. "
                "No fee applies.\n\nMortsDetailing\n2898 West 880 North, Provo, Utah 84601")
        mail.send_email(email, subject, text, reply_to="booking@mortsdetailing.com",
                        sender=os.environ.get("BOOKING_SENDER") or None)
    except Exception:
        logging.exception("customer email failed")
    return out
