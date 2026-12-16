"""Opening hours, package lengths and open-slot calculation (all times Mountain, naive)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Denver")
# weekday (Mon=0) -> (open, close) in minutes after midnight. Sunday absent = closed.
HOURS = {0: (480, 1020), 1: (480, 1020), 2: (480, 1020), 3: (480, 1020), 4: (480, 1020), 5: (540, 1020)}
STEP = 30            # a new appointment may start every 30 minutes
LEAD_HOURS = 12      # no bookings sooner than this from now
MAX_DAYS = 60        # how far ahead customers can book
BUFFER_SHOP = 30     # minutes kept free after a shop appointment
BUFFER_MOBILE = 45   # minutes kept free after a mobile appointment (travel)

_BASE = {
    "Interior - Standard": 60, "Interior - Premium": 120, "Interior - Executive": 240,
    "Exterior - Standard": 60, "Exterior - Premium": 90, "Exterior - Executive": 180,
    "Protection - Ceramic Coating Consumer": 480, "Protection - Ceramic Coating Professional": 480,
    "Protection - Paint Correction": 150,
    "Add-on - Headlight Restoration": 90, "Add-on - Engine Bay Cleaning": 60, "Add-on - Faded Trim Restoration": 60, "Add-on - Exhaust Tip Polishing": 45, "Add-on - Hard Water Spot Removal": 120,
}
# vehicle size -> (price increase %, extra minutes)
SIZES = {
    "Sedan": (0, 0),
    "Small SUV (2-row)": (20, 30),
    "Large SUV (3-row)": (40, 60),
    "Truck": (55, 60),
    "Van": (60, 90),
}
DURATION = dict(_BASE)
for _k, _v in _BASE.items():
    if _k.startswith(("Interior", "Exterior")):
        DURATION["Mobile " + _k] = _v


def buffer_for(package):
    return BUFFER_MOBILE if package.startswith("Mobile") else BUFFER_SHOP


def now_local():
    return datetime.now(TZ).replace(tzinfo=None)


def slots(package, day, busy, now=None, too_cold=None, size="Sedan"):
    """Every start time on `day` that fits `package`, as (start, available).
    A time is unavailable if it is too soon, overlaps a booking (plus buffer), or the forecast is too cold.
    busy = list of (start, block_end) naive datetimes already taken, block_end includes buffer."""
    if too_cold is None:
        from shared import weather
        too_cold = weather.too_cold
    now = now or now_local()
    if package not in DURATION:
        return []
    hours = HOURS.get(day.weekday())
    if not hours:
        return []
    if day > (now + timedelta(days=MAX_DAYS)).date():
        return []
    total = DURATION[package] + SIZES.get(size, SIZES["Sedan"])[1]
    dur = timedelta(minutes=total)
    block = dur + timedelta(minutes=buffer_for(package))
    earliest = now + timedelta(hours=LEAD_HOURS)
    out = []
    minute = hours[0]
    midnight = datetime(day.year, day.month, day.day)
    while minute + total <= hours[1]:
        start = midnight + timedelta(minutes=minute)
        ok = start >= earliest and not any(start < b_end and start + block > b_start for b_start, b_end in busy)
        out.append((start, ok and not too_cold(start)))
        minute += STEP
    return out


def free_slots(package, day, busy, now=None, too_cold=None, size="Sedan"):
    return [s for s, ok in slots(package, day, busy, now, too_cold, size) if ok]


def label(dt):
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'am' if dt.hour < 12 else 'pm'}"


def load_busy(cur, day):
    """Active bookings overlapping `day`."""
    cur.execute("EXEC dbo.usp_GetBusy @Day=%s", (day,))
    return [(r[0], r[1]) for r in cur.fetchall()]
