from django.contrib import admin
from .models import Address, Profile, EmailVerification


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "user", "is_default"]
    list_filter = ["is_default"]
    search_fields = ["name", "phone", "user__username"]


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "notification_email", "email_enabled", "line_enabled"]
    list_filter = ["email_enabled", "line_enabled"]
    search_fields = ["user__username", "notification_email"]


@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):
    list_display = ["email", "user", "is_verified", "created_at"]
    list_filter = ["is_verified"]
    search_fields = ["email", "user__username"]
