"""One-tap Confirm / Decline links added to the booking alert emails that go to the owner."""
import os
from shared import auth

SITE = os.environ.get("SITE_URL", "https://www.mortsdetailing.com").rstrip("/")


def lines(booking_id):
    if booking_id in (None, "?"):
        return []
    out = ["", "ACTION (opens a page with a button; nothing happens until you tap it):"]
    for action, label in (("confirm", "CONFIRM this booking"), ("decline", "DECLINE this booking")):
        out.append(f"{label}: {SITE}/api/owner-action?a={action}&id={int(booking_id)}&s={auth.sign_action(action, booking_id)}")
    return out
