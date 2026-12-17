"""One-tap Confirm / Decline links added to the booking alert emails that go to the owner."""
import os
from shared import auth

SITE = os.environ.get("SITE_URL", "https://www.mortsdetailing.com").rstrip("/")


def _url(action, booking_id):
    return f"{SITE}/api/owner-action?a={action}&id={int(booking_id)}&s={auth.sign_action(action, booking_id)}"


def lines(booking_id):
    """Plain-text fallback (shown by mail apps that cannot display buttons)."""
    if booking_id in (None, "?"):
        return []
    return ["", "CONFIRM this booking: " + _url("confirm", booking_id), "DECLINE this booking: " + _url("decline", booking_id)]


def buttons_html(booking_id):
    """Two tappable buttons for the HTML version of the alert email."""
    if booking_id in (None, "?"):
        return ""
    def btn(action, label, color):
        return (f'<a href="{_url(action, booking_id)}" style="display:inline-block;padding:14px 26px;margin:0 10px 10px 0;'
                f'background:{color};color:#ffffff;font-weight:bold;font-size:16px;text-decoration:none;border-radius:8px">{label}</a>')
    return ('<p style="margin:22px 0 6px">' + btn("confirm", "Confirm booking", "#1a7f37") + btn("decline", "Decline booking", "#b42318")
            + '</p><p style="font-size:12px;color:#6b7694">Opens a page where you press one more button. Nothing changes until you do.</p>')
