"""POST /api/logout -> ends the session."""
import json
import logging

import azure.functions as func

from shared import auth, db


def main(req: func.HttpRequest) -> func.HttpResponse:
    token = auth.cookie_value(req)
    if token:
        try:
            conn = db.connect()
            try:
                cur = conn.cursor()
                cur.execute("EXEC dbo.usp_Logout @TokenHash=%s", (auth.hash_token(token),))
                conn.commit()
            finally:
                conn.close()
        except Exception:
            logging.exception("logout failed")
    return func.HttpResponse(json.dumps({"ok": True}), mimetype="application/json",
                             headers={"Set-Cookie": auth.clear_cookie_header()})
