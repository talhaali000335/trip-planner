from django.contrib import admin

from .models import AuditLog, Trip

admin.site.register(Trip)
admin.site.register(AuditLog)
