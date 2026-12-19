from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as DjangoGroupAdmin, UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group, User
from .models import Address, Profile, EmailVerification


class AdminOnlyMixin:
    """การอ่าน/แก้ไข/ให้สิทธิ์ในระบบสิทธิ์เป็นของแอดมิน/เจ้าของร้านเท่านั้น."""
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(AdminOnlyMixin, DjangoUserAdmin):
    pass


@admin.register(Group)
class GroupAdmin(AdminOnlyMixin, DjangoGroupAdmin):
    pass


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
