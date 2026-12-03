"""MongoDB: finished itinerary documents (best-effort; Postgres stays the source of truth)."""
import logging
from datetime import datetime, timezone

from django.conf import settings
from pymongo import MongoClient

log = logging.getLogger(__name__)
_client = None


def _col():
    global _client
    if not settings.MONGODB_URI:
        return None
    if _client is None:
        _client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=3000)
    col = _client[settings.MONGODB_DB]["itineraries"]
    col.create_index("user_id")
    return col


def save_itinerary(trip) -> None:
    try:
        col = _col()
        if col is None:
            return
        col.replace_one(
            {"_id": str(trip.id)},
            {"_id": str(trip.id), "user_id": trip.user_id, "request": trip.request,
             "result": trip.result, "saved_at": datetime.now(timezone.utc)},
            upsert=True)
    except Exception:
        log.exception("mongo save failed (ignored)")
