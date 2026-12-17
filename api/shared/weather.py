"""Hourly forecast from the National Weather Service (free, no key, US only).
Used to grey out appointment times colder than MIN_TEMP_F. Fails open: if the forecast can't be
loaded, or the date is beyond the ~7-day forecast, no time is blocked."""
import json
import logging
import os
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Denver")
LAT, LON = 40.2338, -111.6585          # Provo, Utah
MIN_TEMP_F = float(os.environ.get("MIN_TEMP_F", "50"))
UA = "(mortsdetailing.com, support@mortsdetailing.com)"
TTL = 1800                              # keep a forecast for 30 minutes

_state = {"grid": None, "at": 0.0, "temps": {}, "retry": 0.0}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read().decode())


def temps():
    """{local hour (naive datetime): temperature in F}."""
    now = time.time()
    if _state["temps"] and now - _state["at"] < TTL:
        return _state["temps"]
    if now < _state["retry"]:
        return _state["temps"]
    try:
        if not _state["grid"]:
            _state["grid"] = _get(f"https://api.weather.gov/points/{LAT},{LON}")["properties"]["forecastHourly"]
        out = {}
        for p in _get(_state["grid"])["properties"]["periods"]:
            t = float(p["temperature"])
            if str(p.get("temperatureUnit", "F")).upper() == "C":
                t = t * 9 / 5 + 32
            start = datetime.fromisoformat(p["startTime"]).astimezone(TZ).replace(tzinfo=None, minute=0, second=0, microsecond=0)
            out[start] = t
        _state.update(temps=out, at=now, retry=0.0)
    except Exception:
        logging.warning("weather forecast unavailable", exc_info=True)
        _state["retry"] = now + 60      # try again in a minute; meanwhile use any older forecast
    return _state["temps"]


def too_cold(start):
    """True only if a forecast exists for that hour and it is below the minimum."""
    t = temps().get(start.replace(minute=0, second=0, microsecond=0))
    return t is not None and t < MIN_TEMP_F


def has_forecast(day):
    return any(h.date() == day for h in temps())
