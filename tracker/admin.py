"""Admin pages manage accounts only. Location models are not registered: the admin has no bypass (P-1)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Device, Subject, User


@admin.register(User)
class TrackerUserAdmin(UserAdmin):
    fieldsets = (
        *UserAdmin.fieldsets,
        ("Perfil", {"fields": ("display_name", "phone", "whatsapp", "signal")}),
    )


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "tid", "kind", "owner")
    fields = ("kind", "user", "owner", "name", "tid", "battery_limit_pct")  # no latest_point


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("label", "subject", "ot_device", "created_at", "revoked_at", "last_point_at")
    fields = ("subject", "label", "ot_device", "revoked_at")  # never the secret hash or status
    readonly_fields = ("subject", "ot_device")

    def has_add_permission(self, request):
        return False  # users add phones from their own page, which shows the QR code once
