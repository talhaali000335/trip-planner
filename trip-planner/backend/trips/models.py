import uuid

from django.conf import settings
from django.db import models


class Trip(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        AWAITING_APPROVAL = "awaiting_approval"
        COMPLETED = "completed"
        REJECTED = "rejected"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trips")
    request = models.JSONField()
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.QUEUED, db_index=True)
    progress = models.JSONField(default=list)   # agent log lines
    partial = models.JSONField(default=dict)    # window/flights/weather/hotels/budget as they arrive
    review = models.JSONField(null=True, blank=True)  # payload shown at the human-approval step
    result = models.JSONField(null=True, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    trip = models.ForeignKey(Trip, null=True, on_delete=models.SET_NULL)
    event = models.CharField(max_length=60)
    detail = models.JSONField(default=dict)  # never put PII / secrets here
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
