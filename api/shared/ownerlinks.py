"""Owner alert emails: a single button to the Admin page, where bookings are confirmed or declined."""
import os

SITE = os.environ.get("SITE_URL", "https://www.mortsdetailing.com").rstrip("/")


def lines(booking_id=None):
    """Plain-text fallback (shown by mail apps that cannot display buttons)."""
    return ["", "Confirm or decline in the admin page: " + SITE + "/admin"]


def buttons_html(booking_id=None):
    return ('<p style="margin:22px 0 6px"><a href="' + SITE + '/admin" style="display:inline-block;padding:14px 26px;'
            'background:#0b1f4f;color:#ffffff;font-weight:bold;font-size:16px;text-decoration:none;border-radius:8px">'
            'Open admin page</a></p>')
