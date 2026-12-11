from datetime import timedelta
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.http import FileResponse, Http404, HttpResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import CreateAPIView, ListAPIView, ListCreateAPIView
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import totp
from .crypto import decrypt_bytes, encrypt_bytes
from .models import (
    Comment, ContactMessage, DocumentAccessLog, IPAsset, Notification, UserProfile,
)
from .permissions import (
    IsAdminOrOwnerReadOnly, can_view_asset_document, get_profile,
)
from .serializers import (
    CommentSerializer, ContactMessageSerializer, DocumentAccessLogSerializer, IPAssetSerializer,
    MeSerializer, NotificationSerializer, RegisterSerializer,
)

# How many days before expiry the reminder email goes out.
EXPIRY_REMINDER_DAYS_BEFORE = 3


def send_expiry_reminder_email(asset):
    """
    Sends the "your IP asset expires in 3 days" email to the asset owner
    and drops a matching row in the bell-icon notification feed. Shared by
    the send_expiry_reminders management command (meant to run daily via
    cron/Celery beat) and AssetExpiryReminderTriggerView (an admin-only
    endpoint for triggering/testing it on demand from the UI).

    Marks expiry_reminder_sent_at so the same expiry never gets emailed
    twice; this flag is automatically cleared if the asset's expiry_date
    is later changed (see IPAsset.save()).

    Returns True if an email was sent, False if it was skipped (already
    sent, no owner, or no email on file).
    """
    if asset.expiry_reminder_sent_at:
        return False
    owner = asset.owner_user
    if not owner or not owner.email:
        return False

    subject = f'Reminder: {asset.title} ({asset.asset_id}) expires in {EXPIRY_REMINDER_DAYS_BEFORE} days'
    message = (
        f'Hi {owner.username},\n\n'
        f'This is a reminder that your {asset.type} "{asset.title}" '
        f'({asset.asset_id}) is set to expire on {asset.expiry_date:%Y-%m-%d}, '
        f'which is in {EXPIRY_REMINDER_DAYS_BEFORE} days.\n\n'
        f'Please log in to Forge and take any action needed before it expires.\n\n'
        f'— Forge'
    )
    try:
        send_mail(
            subject, message, settings.DEFAULT_FROM_EMAIL, [owner.email],
            fail_silently=False,
        )
    except Exception:
        return False

    asset.expiry_reminder_sent_at = timezone.now()
    asset.save(update_fields=['expiry_reminder_sent_at'])
    notify(
        owner, 'expiry_reminder',
        f'{asset.title} ({asset.asset_id}) expires on {asset.expiry_date:%Y-%m-%d} — reminder emailed.',
        asset=asset,
    )
    return True


def notify(user, ntype, message, asset=None):
    """Tiny helper used across the views below to drop a row into the
    bell-icon notification feed. Never raises — a failed notification
    should never block the action that triggered it."""
    try:
        Notification.objects.create(user=user, type=ntype, message=message, asset=asset)
    except Exception:
        pass


class LoginRateThrottle(AnonRateThrottle):
    scope = 'login'


class AssistantRateThrottle(UserRateThrottle):
    scope = 'assistant'

# Salt scopes this signer to exactly one purpose — even if some other part
# of the app ever signs something else with TimestampSigner, tokens can't
# be replayed across purposes.
DOCUMENT_TOKEN_SALT = 'api.ipasset.document-view'
DOCUMENT_TOKEN_MAX_AGE = 60  # seconds — a viewing link is only ever valid for a minute.


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class IPAssetViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for IP assets.
    GET    /api/assets/        list
    POST   /api/assets/        create
    GET    /api/assets/{id}/   retrieve
    PUT    /api/assets/{id}/   update
    PATCH  /api/assets/{id}/   partial update
    DELETE /api/assets/{id}/   delete
    Requires a valid JWT access token (Authorization: Bearer <token>).

    Access rules:
    - Admin accounts (is_staff / is_superuser) see every asset and can
      create, edit, and delete any of them.
    - Regular accounts only ever see the assets *they* uploaded, and can
      upload new ones, but cannot edit or delete any asset (their own
      included) — only an admin can do that.
    """
    queryset = IPAsset.objects.all()
    serializer_class = IPAssetSerializer
    lookup_field = 'asset_id'
    lookup_url_kwarg = 'id'
    permission_classes = [IsAdminOrOwnerReadOnly]

    def get_queryset(self):
        user = self.request.user
        qs = IPAsset.objects.all()
        if user.is_staff or user.is_superuser:
            return qs
        return qs.filter(owner_user=user)

    def perform_create(self, serializer):
        # The uploading account always owns what it uploads — the client
        # can't set this itself.
        instance = serializer.save(owner_user=self.request.user)
        self._encrypt_document_if_present(instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        self._encrypt_document_if_present(instance)

    def _encrypt_document_if_present(self, instance):
        """Encryption-at-rest for uploaded filings/certificates. Runs after
        save so we operate on the file as Django's storage actually wrote
        it, then rewrite it in place with the encrypted bytes."""
        if not instance.document:
            return
        from django.core.files.base import ContentFile

        instance.document.open('rb')
        raw = instance.document.read()
        instance.document.close()
        encrypted = encrypt_bytes(raw)
        if encrypted != raw:
            name = instance.document.name
            storage = instance.document.storage
            storage.delete(name)
            new_name = storage.save(name, ContentFile(encrypted))
            IPAsset.objects.filter(pk=instance.pk).update(document=new_name)

    @action(detail=True, methods=['get'], url_path='document-token')
    def document_token(self, request, id=None):
        """
        GET /api/assets/{id}/document-token/  (requires JWT, like any other
        endpoint here).

        Issues a short-lived (60s) signed token for viewing this asset's
        document. The frontend opens the returned URL directly (e.g. in a
        new tab) — that URL needs no Authorization header, because the
        token itself carries and time-limits the authorization. This is
        what makes "view document" safe to use as a plain link: the link
        stops working a minute after it's issued, and only ever worked for
        the account that requested it.
        """
        asset = self.get_object()
        if not asset.document:
            return Response({'detail': 'This asset has no document attached.'}, status=status.HTTP_404_NOT_FOUND)

        signer = TimestampSigner(salt=DOCUMENT_TOKEN_SALT)
        token = signer.sign(f'{asset.asset_id}:{request.user.id}')
        DocumentAccessLog.objects.create(
            asset=asset, user=request.user, action='token_issued', ip_address=_client_ip(request),
        )
        return Response({'token': token, 'expiresIn': DOCUMENT_TOKEN_MAX_AGE})

    @action(detail=False, methods=['post'], url_path='send-expiry-reminders')
    def send_expiry_reminders(self, request):
        """
        POST /api/assets/send-expiry-reminders/

        Admin-only manual trigger for the 3-day expiry-email reminder, so
        it can be tested/run on demand from the UI. The same logic also
        runs automatically once a day via the send_expiry_reminders
        management command (see api/management/commands/), which is what
        should actually be scheduled with cron / Celery beat in
        production.
        """
        if not (request.user.is_staff or request.user.is_superuser):
            return Response({'detail': 'Admin only.'}, status=status.HTTP_403_FORBIDDEN)

        target_date = timezone.now().date() + timedelta(days=EXPIRY_REMINDER_DAYS_BEFORE)
        due = IPAsset.objects.filter(expiry_date=target_date, expiry_reminder_sent_at__isnull=True)

        sent = [asset.asset_id for asset in due if send_expiry_reminder_email(asset)]
        return Response({'sentCount': len(sent), 'sentAssets': sent})

    @action(detail=True, methods=['get', 'post'], url_path='comments')
    def comments(self, request, id=None):
        """
        GET  /api/assets/{id}/comments/   — thread for this asset
        POST /api/assets/{id}/comments/   body: {"body": "..."}
        Anyone who can already view this asset (owner or admin) can read
        and post; permission scoping is identical to the rest of the asset.
        """
        asset = self.get_object()
        if request.method == 'GET':
            qs = Comment.objects.filter(asset=asset)
            return Response(CommentSerializer(qs, many=True).data)

        body = (request.data.get('body') or '').strip()
        if not body:
            return Response({'detail': 'body is required'}, status=status.HTTP_400_BAD_REQUEST)
        comment = Comment.objects.create(asset=asset, user=request.user, body=body)

        # Notify the other party: if the commenter is the owner, tell every
        # admin; if the commenter is an admin, tell the owner.
        if asset.owner_user_id and asset.owner_user_id != request.user.id:
            notify(asset.owner_user, 'comment', f'New comment on {asset.asset_id}: {body[:80]}', asset=asset)
        else:
            for admin in User.objects.filter(is_staff=True):
                if admin.id != request.user.id:
                    notify(admin, 'comment', f'New comment on {asset.asset_id}: {body[:80]}', asset=asset)

        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='bulk')
    def bulk(self, request):
        """
        POST /api/assets/bulk/  body: {"action": "archive"|"reassign", "ids": ["IP-1001", ...], "value": ...}

        - archive: sets status to 'Abandoned' (no new column added — reuses
          the existing Status choice) on the caller's own assets, or any
          asset if admin.
        - reassign: admin-only — sets owner_user to the User id given in
          "value".
        """
        user = request.user
        bulk_action = request.data.get('action')
        ids = request.data.get('ids') or []
        if bulk_action not in ('archive', 'reassign') or not ids:
            return Response({'detail': 'action and a non-empty ids list are required.'}, status=status.HTTP_400_BAD_REQUEST)

        qs = IPAsset.objects.filter(asset_id__in=ids)
        if not (user.is_staff or user.is_superuser):
            qs = qs.filter(owner_user=user)
            if bulk_action == 'reassign':
                return Response({'detail': 'Only an admin can reassign assets.'}, status=status.HTTP_403_FORBIDDEN)

        affected = []
        if bulk_action == 'archive':
            for asset in qs:
                asset.status = 'Abandoned'
                asset.save(update_fields=['status'])
                affected.append(asset.asset_id)

        elif bulk_action == 'reassign':
            new_owner = User.objects.filter(pk=request.data.get('value')).first()
            if not new_owner:
                return Response({'detail': 'value must be a valid user id.'}, status=status.HTTP_400_BAD_REQUEST)
            for asset in qs:
                asset.owner_user = new_owner
                asset.save(update_fields=['owner_user'])
                affected.append(asset.asset_id)

        return Response({'action': bulk_action, 'affectedCount': len(affected), 'affectedAssets': affected})


class AssetDocumentView(APIView):
    """
    GET /api/assets/{id}/document/?token=...

    Deliberately outside the JWT-authenticated viewset: this is the URL a
    person actually opens (e.g. in a new browser tab), so it can't rely on
    an Authorization header. Instead it trusts nothing but the signed,
    60-second token minted by document_token() above:

    - the token is cryptographically signed (can't be forged or edited)
    - it expires 60 seconds after issue (can't be bookmarked/shared/reused later)
    - it's re-checked against current owner/admin status on every redemption
      (if the asset's owner_user or the account's admin status changed since
      the token was issued, access is denied even within the 60s window)

    There is no other route to this file anywhere in the app — the raw
    /media/ path is not served at all (see backend/urls.py).
    """
    permission_classes = [permissions.AllowAny]  # the token itself is the credential

    def get(self, request, id=None):
        token = request.query_params.get('token', '')
        signer = TimestampSigner(salt=DOCUMENT_TOKEN_SALT)

        try:
            payload = signer.unsign(token, max_age=DOCUMENT_TOKEN_MAX_AGE)
            token_asset_id, token_user_id = payload.rsplit(':', 1)
        except (BadSignature, SignatureExpired, ValueError):
            return Response({'detail': 'This link is invalid or has expired. Request a new one.'}, status=status.HTTP_403_FORBIDDEN)

        asset = IPAsset.objects.filter(asset_id=id).first()
        user = User.objects.filter(id=token_user_id).first()

        if not asset or token_asset_id != asset.asset_id or not user or not asset.document:
            raise Http404

        if not can_view_asset_document(user, asset):
            DocumentAccessLog.objects.create(asset=asset, user=user, action='denied', ip_address=_client_ip(request))
            return Response({'detail': 'You do not have permission to view this document.'}, status=status.HTTP_403_FORBIDDEN)

        DocumentAccessLog.objects.create(asset=asset, user=user, action='viewed', ip_address=_client_ip(request))

        asset.document.open('rb')
        raw = asset.document.read()
        asset.document.close()
        plaintext = decrypt_bytes(raw)  # no-op if the file predates encryption-at-rest

        response = HttpResponse(plaintext, content_type='application/octet-stream')
        response['Content-Disposition'] = f'inline; filename="{asset.document.name.split("/")[-1]}"'
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'no-store'
        return response


class DocumentAccessLogListView(ListAPIView):
    """GET /api/document-access-logs/ — admin-only audit trail of every
    document view/token-issue/denied-access event across all accounts."""
    serializer_class = DocumentAccessLogSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = DocumentAccessLog.objects.all()[:200]


class MeView(APIView):
    """
    GET /api/me/  — returns the logged-in account's identity and role, so
    the frontend can show/hide admin-only controls (edit/delete, full
    visibility of every asset) without guessing.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data)


class ContactMessageCreateView(ListCreateAPIView):
    """
    POST /api/contact/  — public endpoint, no auth required. Used by the
    Contact form on the Home page (and the standalone Contact page) so a
    client can submit a request without logging in.

    GET  /api/contact/  — admin-only. Lets the admin UI list every request
    a client has submitted through that form.
    """
    queryset = ContactMessage.objects.all()
    serializer_class = ContactMessageSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]


class RegisterView(CreateAPIView):
    """
    POST /api/register/  — public endpoint, no auth required. Used by the
    "Create account" form reached from the Login page. Creates a regular
    (non-admin) client account and returns its id/username so the frontend
    can confirm the account (and its id) was created.
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer


class AssistantQueryView(APIView):
    """
    POST /api/assistant/  — powers the "Forge Assistant" dock in the UI.

    Body: {"question": "...", "history": [{"question": "...", "answer": "..."}, ...]}
    Response: {"answer": "...", "configured": true|false}

    The account's own visible assets (same scoping as IPAssetViewSet — an
    admin sees every asset, a regular account sees only what it uploaded)
    plus unread notifications are summarized and sent as context alongside
    the question and prior turns, so answers are grounded in real account
    data and can hold a real back-and-forth conversation rather than
    answering each question in isolation.

    Requires ANTHROPIC_API_KEY to be set in the environment. If it isn't,
    this still returns a 200 with `configured: false` and a friendly
    explanation, rather than a hard error, so the dock keeps working with
    its built-in canned answers on the frontend.
    """
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AssistantRateThrottle]

    # Kept short and factual — this is what lets the assistant explain
    # *how to use* a feature, not just report data about the account.
    PRODUCT_KNOWLEDGE = (
        "Forge feature reference (use only to explain how to do something; "
        "never invent a feature that isn't listed here):\n"
        "- Assets: create/edit under Portfolio > Registry. Types include "
        "Patent, Trademark, Copyright, Trade Secret, Design, Domain Name, "
        "Driving Licence.\n"
        "- Expiry email reminders: each asset owner automatically gets an "
        "email (and a bell-icon notification) 3 days before that asset's "
        "expiry date — no setup needed, and it never sends twice for the "
        "same expiry.\n"
        "- Bulk actions: select assets with the checkboxes in Registry, "
        "then Archive from the bar that appears.\n"
        "- Comments: per-asset thread in that asset's Details panel.\n"
        "- Notifications: bell icon in the navbar.\n"
        "- 2FA: Security page (/security) — set up, verify, or disable.\n"
        "- Data export / deletion request: also on the Security page.\n"
        "- Document access audit log: Dashboard (admin only), exportable "
        "as an Excel file.\n"
    )

    def _visible_assets_qs(self, user):
        qs = IPAsset.objects.all()
        if not (user.is_staff or user.is_superuser):
            qs = qs.filter(owner_user=user)
        return qs

    def _portfolio_context(self, user):
        today = timezone.now().date()
        assets = self._visible_assets_qs(user).order_by('expiry_date')[:50]
        lines = []
        for asset in assets:
            days = (asset.expiry_date - today).days if asset.expiry_date else None
            days_str = f'{days}d' if days is not None else 'no expiry on file'
            lines.append(
                f'- {asset.title} ({asset.type}, {asset.jurisdiction}) — '
                f'status {asset.status}, expires in {days_str}, '
                f'reminder_sent={"yes" if asset.expiry_reminder_sent_at else "no"}'
            )
        assets_block = '\n'.join(lines) if lines else '(no assets on file yet)'

        unread_notifications = Notification.objects.filter(user=user, is_read=False).count()
        role = get_profile(user).role

        return (
            f'Account role: {role}\n'
            f'Unread notifications: {unread_notifications}\n\n'
            f'Assets:\n{assets_block}'
        )

    def post(self, request):
        question = (request.data.get('question') or '').strip()
        if not question:
            return Response({'detail': 'question is required'}, status=status.HTTP_400_BAD_REQUEST)

        # Prior turns from this dock session, so follow-up questions like
        # "which one is that?" or "and the next one after?" actually work.
        raw_history = request.data.get('history') or []
        history_messages = []
        for turn in raw_history[-8:]:  # cap context size
            q = (turn.get('question') or '').strip()
            a = (turn.get('answer') or '').strip()
            if q:
                history_messages.append({'role': 'user', 'content': q})
            if a:
                history_messages.append({'role': 'assistant', 'content': a})

        if not settings.ANTHROPIC_API_KEY:
            return Response({
                'answer': (
                    "The AI assistant isn't fully connected yet — ask the site "
                    "admin to set ANTHROPIC_API_KEY on the backend to enable "
                    "full answers. In the meantime, try the quick-prompt chips."
                ),
                'configured': False,
            })

        context = self._portfolio_context(request.user)
        system_prompt = (
            "You are Forge Assistant, a concise in-app helper for an IP "
            "portfolio management tool. Answer using only the account data "
            "and feature reference below plus the conversation so far — "
            "never invent asset names, dates, or features. Keep answers to "
            "2-4 sentences, plain text, no markdown.\n\n"
            + self.PRODUCT_KNOWLEDGE + "\nAccount data:\n" + context
        )

        messages = history_messages + [{'role': 'user', 'content': question}]

        payload = json.dumps({
            'model': settings.ANTHROPIC_MODEL,
            'max_tokens': 300,
            'system': system_prompt,
            'messages': messages,
        }).encode('utf-8')

        req = urllib.request.Request(
            'https://api.anthropic.com/v1/messages',
            data=payload,
            method='POST',
            headers={
                'Content-Type': 'application/json',
                'x-api-key': settings.ANTHROPIC_API_KEY,
                'anthropic-version': '2023-06-01',
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            text = ''.join(
                block.get('text', '') for block in data.get('content', [])
                if block.get('type') == 'text'
            ).strip()
            return Response({'answer': text or "I couldn't find anything to say about that.", 'configured': True})
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
            return Response({
                'answer': "The assistant is temporarily unavailable — please try again in a moment.",
                'configured': True,
                'error': str(exc),
            }, status=status.HTTP_200_OK)


class LoginView(APIView):
    """
    POST /api/token/  body: {"username": "...", "password": "...", "otp": "123456"}

    Drop-in replacement for simplejwt's TokenObtainPairView (same URL, same
    success response shape: {"access": "...", "refresh": "..."}) that adds
    a 2FA challenge step: if the account has 2FA enabled, the request must
    also include a valid TOTP code, or it's rejected with
    {"twoFactorRequired": true} so the frontend knows to show the code
    field and resubmit — this never changes behavior for accounts that
    haven't enabled 2FA.
    """
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        username = request.data.get('username', '')
        password = request.data.get('password', '')
        otp = request.data.get('otp', '')

        user = authenticate(request, username=username, password=password)
        if not user:
            return Response({'detail': 'No active account found with the given credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        profile = get_profile(user)
        if profile.is_2fa_enabled:
            if not otp:
                return Response({'detail': 'Two-factor code required.', 'twoFactorRequired': True}, status=status.HTTP_401_UNAUTHORIZED)
            if not totp.verify_totp(profile.totp_secret, otp):
                return Response({'detail': 'Invalid two-factor code.', 'twoFactorRequired': True}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)
        profile.last_active_at = timezone.now()
        profile.save(update_fields=['last_active_at'])
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


class TwoFactorSetupView(APIView):
    """
    POST /api/2fa/setup/  — generates (and stores, but does NOT yet enable)
    a new TOTP secret for the logged-in account, and returns it along with
    an otpauth:// provisioning URI the frontend can render as a QR code.
    2FA only actually turns on once the user verifies a code against it
    (see TwoFactorVerifyView) — so a half-finished setup can never lock
    anyone out.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        profile = get_profile(request.user)
        secret = totp.generate_secret()
        profile.totp_secret = secret
        profile.is_2fa_enabled = False
        profile.save(update_fields=['totp_secret', 'is_2fa_enabled'])
        uri = totp.provisioning_uri(secret, request.user.username)
        return Response({'secret': secret, 'provisioningUri': uri})


class TwoFactorVerifyView(APIView):
    """POST /api/2fa/verify/  body: {"otp": "123456"} — confirms the code
    from an authenticator app matches the pending secret, and only then
    flips is_2fa_enabled on."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        profile = get_profile(request.user)
        otp = request.data.get('otp', '')
        if not profile.totp_secret:
            return Response({'detail': 'Call /api/2fa/setup/ first.'}, status=status.HTTP_400_BAD_REQUEST)
        if not totp.verify_totp(profile.totp_secret, otp):
            return Response({'detail': 'Invalid code — check your authenticator app and try again.'}, status=status.HTTP_400_BAD_REQUEST)
        profile.is_2fa_enabled = True
        profile.save(update_fields=['is_2fa_enabled'])
        notify(request.user, 'system', 'Two-factor authentication was enabled on your account.')
        return Response({'is2FAEnabled': True})


class TwoFactorDisableView(APIView):
    """POST /api/2fa/disable/  body: {"password": "..."} — requires the
    account's password (not just an active session) to turn 2FA back off."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        password = request.data.get('password', '')
        if not request.user.check_password(password):
            return Response({'detail': 'Incorrect password.'}, status=status.HTTP_403_FORBIDDEN)
        profile = get_profile(request.user)
        profile.is_2fa_enabled = False
        profile.totp_secret = ''
        profile.save(update_fields=['is_2fa_enabled', 'totp_secret'])
        notify(request.user, 'system', 'Two-factor authentication was disabled on your account.')
        return Response({'is2FAEnabled': False})


class NotificationListView(APIView):
    """
    GET   /api/notifications/       — the logged-in account's own feed
    POST  /api/notifications/       body: {"action": "mark_all_read"}
    PATCH /api/notifications/{id}/  body: {"isRead": true} — mark one read
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user)[:100]
        return Response({
            'results': NotificationSerializer(qs, many=True).data,
            'unreadCount': Notification.objects.filter(user=request.user, is_read=False).count(),
        })

    def post(self, request):
        if request.data.get('action') == 'mark_all_read':
            Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({'unreadCount': 0})


class NotificationDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk=None):
        notification = Notification.objects.filter(pk=pk, user=request.user).first()
        if not notification:
            raise Http404
        if 'isRead' in request.data:
            notification.is_read = bool(request.data['isRead'])
            notification.save(update_fields=['is_read'])
        return Response(NotificationSerializer(notification).data)


class DocumentAccessLogExportView(APIView):
    """GET /api/document-access-logs/export/  — admin-only Excel (.xlsx)
    export of the full audit trail, for compliance reviews."""
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        from openpyxl import Workbook
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter
        from io import BytesIO

        wb = Workbook()
        ws = wb.active
        ws.title = 'Document Access Audit Log'

        headers = ['Asset', 'Title', 'User', 'Action', 'IP Address', 'Accessed At']
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)

        for log in DocumentAccessLog.objects.select_related('asset', 'user').all()[:5000]:
            ws.append([
                log.asset.asset_id, log.asset.title,
                log.user.username if log.user else '(deleted user)',
                log.action, log.ip_address or '',
                log.accessed_at.replace(tzinfo=None) if log.accessed_at else None,
            ])

        # Reasonable auto-width so the file doesn't open with clipped columns.
        widths = [14, 30, 18, 12, 15, 20]
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w

        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        response = HttpResponse(
            buffer.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = 'attachment; filename="document-access-audit-log.xlsx"'
        return response


class UserDataExportView(APIView):
    """GET /api/account/data-export/  — GDPR-style "download everything you
    hold about me" for the logged-in account: their own assets, comments,
    and notifications, as one JSON file."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        payload = {
            'username': user.username,
            'email': user.email,
            'assets': IPAssetSerializer(IPAsset.objects.filter(owner_user=user), many=True).data,
            'comments': CommentSerializer(Comment.objects.filter(user=user), many=True).data,
            'notifications': NotificationSerializer(Notification.objects.filter(user=user), many=True).data,
        }
        response = HttpResponse(json.dumps(payload, indent=2, default=str), content_type='application/json')
        response['Content-Disposition'] = f'attachment; filename="{user.username}-data-export.json"'
        return response


class UserDataDeletionRequestView(APIView):
    """POST /api/account/request-deletion/  — flags the account for
    deletion review. Deliberately does NOT delete anything automatically
    (that's destructive/irreversible) — it timestamps the request and
    notifies every admin so a human follows up, per GDPR's "right to
    erasure" request flow."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        profile = get_profile(request.user)
        profile.deletion_requested_at = timezone.now()
        profile.save(update_fields=['deletion_requested_at'])
        for admin in User.objects.filter(is_staff=True):
            notify(admin, 'system', f'{request.user.username} requested account/data deletion.')
        return Response({'deletionRequestedAt': profile.deletion_requested_at})
