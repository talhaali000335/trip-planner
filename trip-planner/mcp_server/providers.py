"""Travel data providers.

TRAVEL_PROVIDER=mock (default) returns deterministic DEMO data so the whole
system runs without paid API keys. Every item carries "source": "mock" and the
UI shows a demo banner.

To go live: add a function pair here that returns the SAME normalized schema
(see mock_flights / mock_stays) and select it in server.py. Keep provider keys
in this service's env vars only.
"""
import hashlib
import random
from datetime import date

AIRLINES = ["SkyJet", "BlueWing", "Aero Nova", "TransOcean", "Budget Air", "Zephyr"]
STAY_TYPES = [("hostel", 0.35), ("guesthouse", 0.55), ("apartment", 0.8),
              ("hotel", 1.0), ("boutique hotel", 1.3), ("resort", 1.8)]


def price_factor(d: date) -> float:
    """Cheaper midweek, pricier on weekends (demo pricing curve)."""
    return 1.0 + (0.18 if d.weekday() in (4, 5, 6) else -0.08)


def _rng(*parts: str) -> random.Random:
    seed = int(hashlib.sha256("|".join(parts).lower().encode()).hexdigest()[:12], 16)
    return random.Random(seed)


def mock_flights(origin, destination, depart: date, ret: date, travelers: int, sort: str):
    r = _rng(origin, destination)
    base = r.randint(180, 900)
    out = []
    for i in range(6):
        rr = _rng(origin, destination, str(i), depart.isoformat())
        stops = rr.choice([0, 0, 1, 1, 2])
        price = base * (1.15 if stops == 0 else 0.9 if stops == 1 else 0.75)
        price *= price_factor(depart) * rr.uniform(0.9, 1.15) * travelers
        out.append({
            "id": "FL-" + hashlib.md5(f"{origin}{destination}{depart}{i}".encode()).hexdigest()[:8].upper(),
            "airline": AIRLINES[(i + base) % len(AIRLINES)],
            "depart": f"{depart.isoformat()} {rr.randint(5, 21):02d}:{rr.choice(['00', '15', '30', '45'])}",
            "arrive_return": f"{ret.isoformat()} {rr.randint(5, 21):02d}:{rr.choice(['00', '30'])}",
            "stops": stops,
            "duration_hours": round(4 + stops * 2.5 + rr.uniform(0, 4), 1),
            "price_total": round(price, 2),
            "currency": "USD",
            "source": "mock",
        })
    out.sort(key=lambda f: f["price_total"] if sort == "price" else (f["stops"], f["price_total"]))
    return out


def mock_stays(destination, check_in: date, check_out: date, travelers: int,
               max_price_per_night: float, include_cheap: bool):
    r = _rng(destination)
    base = r.randint(60, 140)
    out = []
    for i, (kind, mult) in enumerate(STAY_TYPES * 2):
        if kind in ("hostel", "guesthouse") and not include_cheap:
            continue
        rr = _rng(destination, str(i))
        price = round(base * mult * rr.uniform(0.85, 1.2) * price_factor(check_in), 2)
        if price > max_price_per_night:
            continue
        out.append({
            "id": "ST-" + hashlib.md5(f"{destination}{kind}{i}".encode()).hexdigest()[:8].upper(),
            "name": f"{destination.title()} {kind.title()} {i + 1}",
            "type": kind,
            "rating": round(rr.uniform(3.4, 4.9), 1),
            "price_per_night": price,
            "currency": "USD",
            "location": rr.choice(["City centre", "Old town", "Near station", "Waterfront", "Quiet district"]),
            "source": "mock",
        })
    out.sort(key=lambda s: s["price_per_night"])
    return out
