"""VIN decoding through the free NHTSA vPIC service."""
import json
import logging
import re
import urllib.request

NHTSA_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json"
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")  # VINs never use I, O or Q


def _clean(value, limit):
    value = ("" if value is None else str(value)).strip()
    return value[:limit]


def decode_vin(vin):
    """Return a dict of vehicle fields, or {} if NHTSA is unreachable or has no data."""
    try:
        with urllib.request.urlopen(NHTSA_URL.format(vin=vin), timeout=8) as resp:
            row = (json.load(resp).get("Results") or [{}])[0]
    except Exception:  # network trouble must never block a booking
        logging.warning("VIN decode failed", exc_info=True)
        return {}
    if not row.get("Make"):
        return {}
    year = row.get("ModelYear") or ""
    engine_bits = [
        f"{row['DisplacementL'][:4]}L" if row.get("DisplacementL") else "",
        f"{row['EngineCylinders']}cyl" if row.get("EngineCylinders") else "",
        row.get("FuelTypePrimary") or "",
    ]
    keep = {k: v for k, v in row.items() if v not in ("", None, "Not Applicable")}
    return {
        "year": int(year) if year.isdigit() else None,
        "make": _clean(row.get("Make"), 60) or None,
        "model": _clean(row.get("Model"), 80) or None,
        "trim": _clean(" ".join(x for x in (row.get("Trim"), row.get("Series")) if x), 120) or None,
        "body": _clean(row.get("BodyClass"), 120) or None,
        "engine": _clean(" ".join(b for b in engine_bits if b), 200) or None,
        "raw": json.dumps(keep)[:20000],
    }
