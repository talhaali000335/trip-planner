"""MCP server exposing travel tools. Only this service holds provider API keys.

Protected by a shared bearer token (MCP_AUTH_TOKEN). Provider responses are
cached in MongoDB with a TTL index.
"""
import hmac
import os
from datetime import date, datetime, timedelta, timezone

import httpx
import uvicorn
from mcp.server.fastmcp import FastMCP
from pymongo import AsyncMongoClient
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse

import providers

mcp = FastMCP("travel", stateless_http=True, host="0.0.0.0", port=int(os.getenv("PORT", "8001")))
TIMEOUT = httpx.Timeout(15.0)
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "900"))

# ---------------- MongoDB TTL cache ----------------
_client = None
_index_ready = False


def _col():
    global _client
    uri = os.getenv("MONGODB_URI")
    if not uri:
        return None
    if _client is None:
        _client = AsyncMongoClient(uri, serverSelectionTimeoutMS=3000)
    return _client[os.getenv("MONGODB_DB", "tripplanner")]["provider_cache"]


async def cached(key: str, fn, ttl: int = CACHE_TTL):
    global _index_ready
    col = _col()
    if col is None:
        return await fn()
    try:
        doc = await col.find_one({"_id": key})
        if doc:
            return doc["value"]
    except Exception:
        pass  # cache is best-effort
    value = await fn()
    try:
        if not _index_ready:
            await col.create_index("expires_at", expireAfterSeconds=0)
            _index_ready = True
        await col.replace_one(
            {"_id": key},
            {"_id": key, "value": value, "expires_at": datetime.now(timezone.utc) + timedelta(seconds=ttl)},
            upsert=True,
        )
    except Exception:
        pass
    return value


# ---------------- Weather (Open-Meteo, no key) ----------------
async def _geocode(place: str):
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": place, "count": 1})
        r.raise_for_status()
        res = r.json().get("results")
        if not res:
            raise ValueError(f"Unknown place: {place}")
        return res[0]["latitude"], res[0]["longitude"]


def _minus_year(d: date) -> date:
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # Feb 29
        return d.replace(year=d.year - 1, day=28)


async def _daily_weather(destination: str, start: date, end: date) -> dict:
    """Forecast if within ~15 days, otherwise last year's same dates (typical climate)."""
    lat, lon = await _geocode(destination)
    today = date.today()
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        if end <= today + timedelta(days=15):
            basis = "forecast"
            r = await c.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": lat, "longitude": lon, "timezone": "auto",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "start_date": start.isoformat(), "end_date": end.isoformat()})
            r.raise_for_status()
            d = r.json()["daily"]
            rain = d["precipitation_probability_max"]
        else:
            basis = "last_year_same_dates"
            s, e = _minus_year(start), _minus_year(end)
            r = await c.get("https://archive-api.open-meteo.com/v1/archive", params={
                "latitude": lat, "longitude": lon, "timezone": "auto",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
                "start_date": s.isoformat(), "end_date": e.isoformat()})
            r.raise_for_status()
            d = r.json()["daily"]
            rain = [100 if (p or 0) >= 1 else 0 for p in d["precipitation_sum"]]
    return {"basis": basis, "days": [
        {"date": dt, "tmax_c": hi, "tmin_c": lo, "rain_chance": rn}
        for dt, hi, lo, rn in zip(d["time"], d["temperature_2m_max"], d["temperature_2m_min"], rain)]}


@mcp.tool()
async def get_weather(destination: str, start_date: str, end_date: str) -> dict:
    """Daily weather for the trip. Returns {basis, days:[{date,tmax_c,tmin_c,rain_chance}]}."""
    s, e = date.fromisoformat(start_date), date.fromisoformat(end_date)
    key = f"weather:{destination.lower()}:{s}:{e}"
    return await cached(key, lambda: _daily_weather(destination, s, e), ttl=3600)


@mcp.tool()
async def best_travel_window(destination: str, origin: str, start_date: str, end_date: str,
                             flexible_days: int = 0) -> dict:
    """Pick the best start date within +/- flexible_days by (demo) price factor and rain chance."""
    s, e = date.fromisoformat(start_date), date.fromisoformat(end_date)
    nights = (e - s).days
    flexible_days = max(0, min(int(flexible_days), 7))
    candidates = []
    for shift in range(-flexible_days, flexible_days + 1):
        ws = s + timedelta(days=shift)
        if ws < date.today():
            continue
        candidates.append((shift, ws, ws + timedelta(days=nights)))
    if not candidates:
        candidates = [(0, s, e)]
    rain_by_date = {}
    try:
        w = await get_weather(destination, candidates[0][1].isoformat(), candidates[-1][2].isoformat())
        rain_by_date = {d["date"][5:]: (d["rain_chance"] or 0) for d in w["days"]}
    except Exception:
        pass  # weather is optional for scoring
    best = None
    for shift, ws, we in candidates:
        price = sum(providers.price_factor(ws + timedelta(days=i)) for i in range(nights + 1)) / (nights + 1)
        days = [(ws + timedelta(days=i)).isoformat()[5:] for i in range(nights + 1)]
        rains = [rain_by_date[d] for d in days if d in rain_by_date]
        rain = sum(rains) / len(rains) if rains else 30
        score = price * 100 + rain * 0.3  # lower is better
        if best is None or score < best["score"]:
            best = {"start_date": ws.isoformat(), "end_date": we.isoformat(), "nights": nights,
                    "shifted_by": shift, "avg_rain_chance": round(rain), "score": round(score, 1),
                    "options_checked": len(candidates)}
    return best


# ---------------- Flights & stays ----------------
def _provider():
    return os.getenv("TRAVEL_PROVIDER", "mock")


@mcp.tool()
async def search_flights(origin: str, destination: str, depart_date: str, return_date: str,
                         travelers: int = 1, sort: str = "best") -> dict:
    """Flights as {items:[{id,airline,depart,stops,duration_hours,price_total,currency,source}]}."""
    d, r = date.fromisoformat(depart_date), date.fromisoformat(return_date)
    travelers = max(1, min(int(travelers), 9))
    if _provider() == "mock":
        return {"items": providers.mock_flights(origin, destination, d, r, travelers, sort)}
    raise NotImplementedError("Add your flight provider in providers.py and call it here")


@mcp.tool()
async def search_stays(destination: str, check_in: str, check_out: str, travelers: int = 1,
                       max_price_per_night: float = 300, include_cheap_options: bool = True) -> dict:
    """Stays as {items:[{id,name,type,rating,price_per_night,currency,location,source}]}."""
    ci, co = date.fromisoformat(check_in), date.fromisoformat(check_out)
    if _provider() == "mock":
        return {"items": providers.mock_stays(destination, ci, co, travelers, float(max_price_per_night),
                                              bool(include_cheap_options))}
    raise NotImplementedError("Add your hotel provider in providers.py and call it here")


# ---------------- Health + auth wrapper ----------------
@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request):
    return PlainTextResponse("ok")


class BearerAuth:
    """Pure-ASGI middleware: require Authorization: Bearer <MCP_AUTH_TOKEN> (except /health)."""

    def __init__(self, app):
        self.app = app
        self.token = os.getenv("MCP_AUTH_TOKEN", "")

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] != "/health":
            headers = dict(scope["headers"])
            supplied = headers.get(b"authorization", b"").decode()
            expected = f"Bearer {self.token}"
            if not self.token or not hmac.compare_digest(supplied, expected):
                await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


app = BearerAuth(mcp.streamable_http_app())

if __name__ == "__main__":
    if not os.getenv("MCP_AUTH_TOKEN"):
        raise SystemExit("MCP_AUTH_TOKEN must be set")
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8001")))
