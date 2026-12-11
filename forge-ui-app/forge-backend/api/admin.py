from django.contrib import admin
from .models import (
    Comment, ContactMessage, DocumentAccessLog, IPAsset, Notification, UserProfile,
)


@admin.register(IPAsset)
class IPAssetAdmin(admin.ModelAdmin):
    list_display = ('asset_id', 'title', 'type', 'status', 'jurisdiction', 'expiry_date', 'owner_user', 'expiry_reminder_sent_at')
    list_filter = ('type', 'status')
    search_fields = ('title', 'asset_id', 'application_number')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(DocumentAccessLog)
class DocumentAccessLogAdmin(admin.ModelAdmin):
    list_display = ('asset', 'user', 'action', 'ip_address', 'accessed_at')
    list_filter = ('action',)
    readonly_fields = ('accessed_at',)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'is_2fa_enabled', 'terms_accepted_at', 'deletion_requested_at')
    list_filter = ('role', 'is_2fa_enabled')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('totp_secret',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'message', 'is_read', 'created_at')
    list_filter = ('type', 'is_read')
    readonly_fields = ('created_at',)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('asset', 'user', 'created_at')
    readonly_fields = ('created_at',)
