import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from pydantic import ValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from agents.runner import resume_trip, start_trip
from agents.schemas import TripRequest

from .models import AuditLog, Trip

User = get_user_model()
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
ACTIVE = (Trip.Status.QUEUED, Trip.Status.RUNNING)


def health(_request):
    return JsonResponse({"status": "ok"})


def audit(user, event, trip=None, **detail):
    AuditLog.objects.create(user=user, trip=trip, event=event, detail=detail)


def trip_dict(t: Trip, detail=False):
    d = {"id": str(t.id), "status": t.status, "request": t.request, "created_at": t.created_at,
         "has_result": t.result is not None}
    if detail:
        d.update(progress=t.progress, partial=t.partial, review=t.review, result=t.result, error=t.error)
    return d


class LoginView(TokenObtainPairView):
    throttle_scope = "login"
    permission_classes = [AllowAny]
    authentication_classes: list = []


class RegisterView(APIView):
    throttle_scope = "register"
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        username = str(request.data.get("username", ""))
        password = str(request.data.get("password", ""))
        if not USERNAME_RE.match(username):
            return Response({"error": "Username: 3-30 chars, letters/numbers/._-"}, status=400)
        try:
            validate_password(password, user=User(username=username))
        except DjangoValidationError as e:
            return Response({"error": " ".join(e.messages)}, status=400)
        if User.objects.filter(username__iexact=username).exists():
            return Response({"error": "Username is taken"}, status=400)
        user = User.objects.create_user(username=username, password=password)
        audit(user, "register")
        return Response({"id": user.id, "username": user.username}, status=201)


class TripListCreate(APIView):
    def get(self, request):
        return Response([trip_dict(t) for t in request.user.trips.all()[:50]])

    def post(self, request):
        try:
            req = TripRequest(**request.data)
        except ValidationError as e:
            msgs = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
            return Response({"error": "; ".join(msgs)}, status=400)
        except TypeError:
            return Response({"error": "Invalid body"}, status=400)

        since = timezone.now() - timedelta(days=1)
        if request.user.trips.filter(created_at__gte=since).count() >= settings.MAX_TRIPS_PER_DAY:
            return Response({"error": "Daily trip limit reached"}, status=429)
        if request.user.trips.filter(status__in=ACTIVE).count() >= 2:
            return Response({"error": "You already have trips running"}, status=409)

        payload = req.model_dump(mode="json")
        trip = Trip.objects.create(user=request.user, request=payload, status=Trip.Status.RUNNING)
        audit(request.user, "trip_created", trip, destination=req.destination, style=req.style)
        start_trip(trip.id, payload)
        return Response(trip_dict(trip, detail=True), status=202)


class TripDetail(APIView):
    def get(self, request, pk):
        trip = request.user.trips.filter(pk=pk).first()
        if not trip:
            return Response(status=404)
        return Response(trip_dict(trip, detail=True))

    def delete(self, request, pk):
        deleted, _ = request.user.trips.filter(pk=pk).delete()
        return Response(status=204 if deleted else 404)


class TripDecision(APIView):
    def post(self, request, pk):
        action = request.data.get("action")
        if action not in ("approve", "edit", "reject"):
            return Response({"error": "action must be approve, edit or reject"}, status=400)
        feedback = str(request.data.get("feedback", ""))[:500]
        if action == "edit" and not feedback.strip():
            return Response({"error": "Tell the planner what to change"}, status=400)
        # Atomic claim: only one request can move awaiting_approval -> running.
        claimed = Trip.objects.filter(pk=pk, user=request.user,
                                      status=Trip.Status.AWAITING_APPROVAL).update(status=Trip.Status.RUNNING)
        if not claimed:
            return Response({"error": "Trip is not waiting for approval"}, status=status.HTTP_409_CONFLICT)
        trip = Trip.objects.get(pk=pk)
        audit(request.user, f"human_{action}", trip)
        resume_trip(trip.id, {"action": action, "feedback": feedback})
        return Response(trip_dict(trip, detail=True), status=202)
