"""Site on/off switch (maintenance mode). Controlled from the Admin page. Fails open: if the database cannot be read, the site stays up."""
import json
import logging
import time

import azure.functions as func

from shared import db

_cache = {"at": 0.0, "on": False, "msg": ""}
DEFAULT_MESSAGE = "We are making improvements and will be back soon."


def state(force=False):
    now = time.time()
    if not force and now - _cache["at"] < 15:
        return _cache["on"], _cache["msg"]
    try:
        conn = db.connect()
        try:
            cur = conn.cursor()
            cur.execute("EXEC dbo.usp_GetMaintenance")
            row = cur.fetchone()
        finally:
            conn.close()
        _cache.update(at=now, on=bool(row and row[0]), msg=(row[1] if row and row[1] else DEFAULT_MESSAGE))
    except Exception:
        logging.exception("maintenance state failed")
        _cache.update(at=now, on=False, msg=DEFAULT_MESSAGE)
    return _cache["on"], _cache["msg"]


def set_state(on, message):
    conn = db.connect()
    try:
        cur = conn.cursor()
        cur.execute("EXEC dbo.usp_SetMaintenance @IsOn=%s, @Message=%s", (1 if on else 0, (message or DEFAULT_MESSAGE)[:500]))
        conn.commit()
    finally:
        conn.close()
    _cache.update(at=0.0)


def _admin_request(req):
    """True when the request names an admin email (so the owner can still sign in while the site is closed)."""
    if req is None:
        return False
    try:
        from shared import admin
        email = str((req.get_json() or {}).get("email", "")).strip().lower()
        return bool(email) and email in admin.admin_emails()
    except Exception:
        return False


def blocked(req=None, allow_admin=False):
    """Returns a 503 response while the site is closed, otherwise None. Call at the top of public functions.
    With allow_admin=True, a request for an admin email is let through (sign-in only)."""
    on, msg = state()
    if not on:
        return None
    if allow_admin and _admin_request(req):
        return None
    return func.HttpResponse(json.dumps({"error": "The site is temporarily closed for maintenance. " + msg, "maintenance": True}),
                             status_code=503, mimetype="application/json")
