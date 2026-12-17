"""Optional text-message alert to the owner via Azure Communication Services SMS.
Turns on only when these app settings exist (otherwise it silently does nothing):
  ACS_CONNECTION_STRING  (already set for email)
  SMS_FROM               your ACS toll-free number, like +18335551234
  SMS_TO                 your cell number, like +13852230877
Never raises: a text problem must never lose or block a booking."""
import logging
import os


def send_owner_text(body):
    sender, to = os.environ.get("SMS_FROM"), os.environ.get("SMS_TO")
    if not (sender and to and os.environ.get("ACS_CONNECTION_STRING")):
        return False
    try:
        from azure.communication.sms import SmsClient
        client = SmsClient.from_connection_string(os.environ["ACS_CONNECTION_STRING"])
        client.send(from_=sender, to=[to], message=body[:300])
        return True
    except Exception:
        logging.exception("text alert failed")
        return False
