from django.contrib import admin

from .models import Client, Mailing, MailingAttempt, Message


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("email", "full_name", "owner", "created_at")
    list_filter = ("owner", "created_at")
    search_fields = ("email", "full_name")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("email", "full_name", "owner", "comment")}),
        ("Dates", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "owner", "created_at")
    list_filter = ("owner", "created_at")
    search_fields = ("subject", "body")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("subject", "body", "owner")}),
        ("Dates", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    list_display = ("id", "message", "start_time", "end_time", "status", "owner")
    list_filter = ("status", "owner", "start_time", "end_time")
    search_fields = ("message__subject",)
    readonly_fields = ("created_at", "updated_at", "status")
    filter_horizontal = ("recipients",)
    fieldsets = (
        (None, {"fields": ("message", "owner", "recipients")}),
        ("Timing", {"fields": ("start_time", "end_time", "status")}),
        ("Dates", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


@admin.register(MailingAttempt)
class MailingAttemptAdmin(admin.ModelAdmin):
    list_display = ("mailing", "client", "attempt_time", "status")
    list_filter = ("status", "attempt_time", "mailing")
    search_fields = ("client__email", "server_response")
    readonly_fields = ("attempt_time",)
    fieldsets = (
        (None, {"fields": ("mailing", "client", "status")}),
        ("Server Info", {"fields": ("server_response",), "classes": ("collapse",)}),
        ("Date", {"fields": ("attempt_time",)}),
    )
