"""Send email with Azure Communication Services.
App settings: ACS_CONNECTION_STRING, MAIL_SENDER (an address on your ACS domain),
BOOKING_SENDER (optional; booking@ address added in ACS, used for customer booking emails),
REPLY_TO (optional; replies go here, default support@mortsdetailing.com)."""
import html as _html
import os
from azure.communication.email import EmailClient


def send_email(to, subject, text, reply_to=None, sender=None, html=None):
    client = EmailClient.from_connection_string(os.environ["ACS_CONNECTION_STRING"])
    message = {
        "senderAddress": sender or os.environ["MAIL_SENDER"],
        "recipients": {"to": [{"address": to}]},
        "content": {"subject": subject, "plainText": text},
        "replyTo": [{"address": reply_to or os.environ.get("REPLY_TO", "support@mortsdetailing.com")}],
    }
    if html:
        message["content"]["html"] = html
    client.begin_send(message)  # fire and forget; we don't wait for delivery


def html_from_text(text, extra_html=""):
    """Simple HTML version of a plain-text email (line breaks kept), with optional extra HTML (buttons) at the end."""
    body = _html.escape(text).replace("\n", "<br>")
    return ('<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1c2540">'
            + body + extra_html + "</div>")
