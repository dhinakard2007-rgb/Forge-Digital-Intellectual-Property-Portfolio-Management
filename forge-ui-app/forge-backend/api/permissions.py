from rest_framework import permissions


def get_profile(user):
    """Every account gets a UserProfile lazily (defaults to role='client',
    2FA off) — this is the ONLY place profiles are fetched/created so every
    call site stays consistent."""
    from .models import UserProfile
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def has_role(user, *roles):
    if user.is_staff or user.is_superuser:
        return True
    return get_profile(user).role in roles


class IsAuthenticatedAndActive(permissions.IsAuthenticated):
    """
    Same as the stock IsAuthenticated, plus an opt-in inactivity timeout:
    if INACTIVITY_TIMEOUT_MINUTES is set (0 = disabled, the default — so
    this changes nothing unless explicitly configured) and this account
    hasn't made a request in that long, the request is rejected with a 401
    so the frontend can force a re-login, even though the JWT itself
    hasn't technically expired.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        from django.conf import settings
        from django.utils import timezone

        timeout_minutes = getattr(settings, 'INACTIVITY_TIMEOUT_MINUTES', 0)
        profile = get_profile(request.user)
        now = timezone.now()

        if timeout_minutes:
            if profile.last_active_at and (now - profile.last_active_at).total_seconds() > timeout_minutes * 60:
                return False

        profile.last_active_at = now
        profile.save(update_fields=['last_active_at'])
        return True


class IsAdminOrOwnerReadOnly(permissions.BasePermission):
    """
    - Admin accounts (is_staff or is_superuser) can list, view, create,
      edit, and delete every IP asset.
    - Regular accounts can create (upload) new assets and can view assets
      they uploaded, but cannot edit or delete anything — not even their
      own uploads. Object-level visibility for non-admins is additionally
      enforced by the viewset's get_queryset().
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        # Non-admins: allowed to list/retrieve (queryset is scoped to their
        # own uploads), to create new uploads, and to view/add comments on
        # their own asset — but not to edit/delete an asset itself.
        # bulk is scoped further to the caller's own assets inside the view
        # itself. send_expiry_reminders is admin-only, enforced in the view.
        self_service_actions = ('create', 'comments', 'bulk', 'send_expiry_reminders')
        if request.method in permissions.SAFE_METHODS or view.action in self_service_actions:
            return True

        return False

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff or request.user.is_superuser:
            return True

        if request.method in permissions.SAFE_METHODS:
            return obj.owner_user_id == request.user.id

        # Exception: an owner can comment on their own asset even though
        # they can't otherwise edit/delete it directly.
        owner_allowed_actions = ('comments',)
        if getattr(view, 'action', None) in owner_allowed_actions:
            return obj.owner_user_id == request.user.id

        return False


def can_view_asset_document(user, asset):
    """Shared rule used by both the DRF permission above and the raw
    document-streaming view: an account may view a document only if it
    uploaded that asset, or if it's staff/admin."""
    if not (user and user.is_authenticated):
        return False
    if user.is_staff or user.is_superuser:
        return True
    return asset.owner_user_id == user.id
