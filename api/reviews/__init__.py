"""GET /api/reviews -> Google rating and recent reviews for the business (Places API).
Needs app settings GOOGLE_PLACES_KEY and GOOGLE_PLACE_ID. Without them it returns {} and the home page hides the section."""
import json
import logging
import os
import time
import urllib.request

import azure.functions as func

_CACHE = {"at": 0.0, "body": None}
_TTL = 6 * 3600


def _resp(body, status=200):
    return func.HttpResponse(json.dumps(body), status_code=status, mimetype="application/json",
                             headers={"Cache-Control": "public, max-age=3600"})


def _fetch(key, pid):
    req = urllib.request.Request(
        "https://places.googleapis.com/v1/places/" + pid,
        headers={"X-Goog-Api-Key": key,
                 "X-Goog-FieldMask": "rating,userRatingCount,reviews.rating,reviews.text,reviews.authorAttribution.displayName,reviews.relativePublishTimeDescription"})
    with urllib.request.urlopen(req, timeout=8) as r:
        d = json.loads(r.read().decode("utf-8"))
    out = []
    for v in (d.get("reviews") or [])[:5]:
        text = ((v.get("text") or {}).get("text") or "").strip()
        if not text:
            continue
        if len(text) > 320:
            text = text[:317].rstrip() + "..."
        out.append({"author": (v.get("authorAttribution") or {}).get("displayName", "Google user"),
                    "rating": int(v.get("rating") or 0), "text": text,
                    "when": v.get("relativePublishTimeDescription", "")})
    return {"rating": d.get("rating"), "count": d.get("userRatingCount"), "reviews": out,
            "url": "https://search.google.com/local/reviews?placeid=" + pid,
            "writeUrl": "https://search.google.com/local/writereview?placeid=" + pid}


def main(req: func.HttpRequest) -> func.HttpResponse:
    key, pid = os.environ.get("GOOGLE_PLACES_KEY", ""), os.environ.get("GOOGLE_PLACE_ID", "")
    if not key or not pid:
        return _resp({})
    if _CACHE["body"] is not None and time.time() - _CACHE["at"] < _TTL:
        return _resp(_CACHE["body"])
    try:
        body = _fetch(key, pid)
    except Exception:
        logging.exception("reviews fetch failed")
        return _resp(_CACHE["body"] or {})
    _CACHE.update(at=time.time(), body=body)
    return _resp(body)
