"""GET /api/site-status -> {maintenance: bool, message: str}. Public. Used by every page to show the closed notice."""
import json

import azure.functions as func

from shared import maintenance


def main(req: func.HttpRequest) -> func.HttpResponse:
    on, msg = maintenance.state()
    return func.HttpResponse(json.dumps({"maintenance": on, "message": msg}), mimetype="application/json",
                             headers={"Cache-Control": "no-store"})
