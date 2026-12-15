"""Send email with Azure Communication Services.
App settings: ACS_CONNECTION_STRING, MAIL_SENDER (an address on your ACS domain)."""
import os
from azure.communication.email import EmailClient


def send_email(to, subject, text):
    client = EmailClient.from_connection_string(os.environ["ACS_CONNECTION_STRING"])
    message = {
        "senderAddress": os.environ["MAIL_SENDER"],
        "recipients": {"to": [{"address": to}]},
        "content": {"subject": subject, "plainText": text},
    }
    client.begin_send(message)  # fire and forget; we don't wait for delivery
