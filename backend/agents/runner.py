"""Runs the graph in a background thread and mirrors progress into Postgres.

The React app polls GET /api/trips/<id>/ for progress. LangGraph state itself
is checkpointed in Postgres, so a paused (awaiting approval) trip survives
restarts and can be resumed by any worker.
"""
import asyncio
import logging
import sys
import threading

from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import close_old_connections
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command

from .graph import PlannerError, build_graph

log = logging.getLogger(__name__)
PARTIAL_KEYS = ("window", "flights", "weather", "hotels", "budget")

if sys.platform == "win32":  # psycopg async needs the selector loop on Windows
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _update_trip(trip_id, log_lines=None, partial=None, **fields):
    from trips.models import Trip
    trip = Trip.objects.get(pk=trip_id)
    if log_lines:
        trip.progress = (trip.progress + log_lines)[-100:]
    if partial:
        trip.partial = {**trip.partial, **partial}
    for k, v in fields.items():
        setattr(trip, k, v)
    trip.save()
    return trip


async def _run(trip_id, graph_input):
    update = sync_to_async(_update_trip, thread_sensitive=False)
    config = {"configurable": {"thread_id": str(trip_id)}, "recursion_limit": 80}
    async with AsyncPostgresSaver.from_conn_string(settings.LANGGRAPH_DB_URI) as saver:
        await saver.setup()
        graph = build_graph(saver)
        async for chunk in graph.astream(graph_input, config, stream_mode="updates"):
            for node, upd in chunk.items():
                if node == "__interrupt__" or not isinstance(upd, dict):
                    continue
                partial = {k: upd[k] for k in PARTIAL_KEYS if k in upd}
                await update(trip_id, log_lines=upd.get("log"), partial=partial or None)
        snap = await graph.aget_state(config)

    if snap.next:  # paused at human_review
        payload = next((t.interrupts[0].value for t in snap.tasks if t.interrupts), None)
        await update(trip_id, status="awaiting_approval", review=payload)
        return
    v = snap.values
    if v.get("status") == "approved":
        result = {"plan": v["plan"], "budget": v["budget"], "selected": v["selected"],
                  "window": v["window"], "weather": v.get("weather"), "issues": v.get("issues", [])}
        trip = await update(trip_id, status="completed", result=result, review=None)
        from trips import mongo
        await sync_to_async(mongo.save_itinerary, thread_sensitive=False)(trip)
    elif v.get("status") == "rejected_by_user":
        await update(trip_id, status="rejected", review=None)
    else:
        await update(trip_id, status="rejected", error="; ".join(v.get("issues", []))[:500] or "Request rejected")


def _thread_main(trip_id, graph_input):
    try:
        asyncio.run(_run(trip_id, graph_input))
    except PlannerError as e:
        log.warning("trip %s: %s", trip_id, e)
        _update_trip(trip_id, status="failed", error=str(e), log_lines=["error: " + str(e)])
    except Exception:
        log.exception("trip %s failed", trip_id)
        try:
            _update_trip(trip_id, status="failed", error="The planner hit an error. Please try again.",
                         log_lines=["error: run failed"])
        except Exception:
            log.exception("could not record failure")
    finally:
        close_old_connections()


def _spawn(trip_id, graph_input):
    threading.Thread(target=_thread_main, args=(trip_id, graph_input), daemon=True).start()


def start_trip(trip_id, request: dict):
    _spawn(trip_id, {"request": request})


def resume_trip(trip_id, decision: dict):
    _spawn(trip_id, Command(resume=decision))