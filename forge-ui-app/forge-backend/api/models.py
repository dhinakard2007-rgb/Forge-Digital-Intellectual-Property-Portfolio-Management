from django.conf import settings
from django.db import models


class IPAsset(models.Model):
    TYPE_CHOICES = [
        ('Patent', 'Patent'),
        ('Trademark', 'Trademark'),
        ('Copyright', 'Copyright'),
        ('Trade Secret', 'Trade Secret'),
        ('Design', 'Design'),
        ('Driving Licence', 'Driving Licence'),
        ('Domain Name', 'Domain Name'),
    ]

    STATUS_CHOICES = [
        ('Granted', 'Granted'),
        ('Registered', 'Registered'),
        ('Pending', 'Pending'),
        ('Under Review', 'Under Review'),
        ('Expired', 'Expired'),
        ('Abandoned', 'Abandoned'),
    ]

    # Public-facing id, e.g. "IP-1001" — matches the frontend's id format.
    asset_id = models.CharField(max_length=20, unique=True, blank=True)

    title = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    jurisdiction = models.CharField(max_length=255)
    application_number = models.CharField(max_length=100, blank=True, default='')
    owner = models.CharField(max_length=255, blank=True, default='')

    # The account that uploaded this asset. Used to restrict non-admin users
    # to seeing only the assets they personally uploaded. Admin (staff/superuser)
    # accounts can see, edit, and delete every asset regardless of who uploaded it.
    owner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='ip_assets',
    )
    filing_date = models.DateField(null=True, blank=True)
    registration_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, default='')

    # Soft copy of the patent/trademark/etc. document (PDF, DOC, image scan...).
    # Optional — assets can exist without a file attached. This is never
    # served directly (no direct /media/ URL is routed) — it can only be
    # reached through the short-lived signed-token endpoint in views.py, so
    # a document is never viewable by anyone except its owner or an admin,
    # even if someone has a copy of the URL.
    document = models.FileField(upload_to='ip_documents/%Y/%m/', null=True, blank=True)

    # --- Expiry email reminder ---
    # Set once a "your IP asset expires in 3 days" email has actually been
    # sent for this asset, so the reminder job/endpoint never emails the
    # same expiry twice. Cleared automatically whenever expiry_date changes
    # (see save()), so re-filing/extending an asset re-arms the reminder.
    expiry_reminder_sent_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.asset_id:
            count = IPAsset.objects.count()
            self.asset_id = f'IP-{1001 + count}'
        if self.pk:
            previous_expiry = IPAsset.objects.filter(pk=self.pk).values_list('expiry_date', flat=True).first()
            if previous_expiry != self.expiry_date:
                self.expiry_reminder_sent_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.asset_id} — {self.title}'


class DocumentAccessLog(models.Model):
    """
    Audit trail for the secure document viewer. Every time a signed
    view-token is issued, and every time it's actually redeemed to stream
    the file, a row is written here — so an admin can see exactly who
    opened which document and when (chain-of-custody style record).
    """
    ACTION_CHOICES = [
        ('token_issued', 'Token issued'),
        ('viewed', 'Document viewed'),
        ('denied', 'Access denied'),
    ]

    asset = models.ForeignKey(IPAsset, on_delete=models.CASCADE, related_name='access_logs')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='document_access_logs')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    accessed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-accessed_at']

    def __str__(self):
        who = self.user.username if self.user else 'unknown'
        return f'{who} — {self.action} — {self.asset.asset_id}'


class UserProfile(models.Model):
    """
    Extends the built-in User with role-based access control and TOTP-based
    2FA. Kept as a separate one-to-one table rather than a custom User model
    so none of the existing auth/login code has to change.
    """
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('attorney', 'Attorney'),
        ('paralegal', 'Paralegal'),
        ('finance', 'Finance'),
        ('client', 'Client'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')

    # TOTP secret (base32), only present once the user has started/finished
    # enrolling in 2FA. is_2fa_enabled flips true only after they've verified
    # a code against the secret, so a half-finished setup can't lock anyone out.
    totp_secret = models.CharField(max_length=32, blank=True, default='')
    is_2fa_enabled = models.BooleanField(default=False)

    # Simple inactivity-based session control, enforced in a piece of
    # middleware — not a Django setting, so it can be tuned per-account later.
    last_active_at = models.DateTimeField(null=True, blank=True)

    # GDPR-style consent tracking.
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    terms_version = models.CharField(max_length=20, blank=True, default='')

    # GDPR "right to erasure" — set when the account requests deletion;
    # deliberately not auto-processed (see UserDataDeletionRequestView).
    # GDPR-style "please delete my data" request. Deliberately NOT an
    # automatic delete — a real deletion is destructive and irreversible,
    # so this just flags the account for an admin to action, with a
    # timestamped record of when the request was made.
    deletion_requested_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.user.username} profile ({self.role})'


class Notification(models.Model):
    """Bell-icon feed. Created by signals/helpers elsewhere (expiry
    reminder, comment posted, document accessed, etc.)."""
    TYPE_CHOICES = [
        ('expiry_reminder', 'Expiry reminder'),
        ('comment', 'New comment'),
        ('document_access', 'Document access'),
        ('system', 'System'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='system')
    message = models.CharField(max_length=500)
    asset = models.ForeignKey(IPAsset, null=True, blank=True, on_delete=models.CASCADE, related_name='notifications')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} — {self.type}'


class Comment(models.Model):
    """In-app comment thread on an individual asset."""
    asset = models.ForeignKey(IPAsset, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comments')
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.user.username} on {self.asset.asset_id}'


class ContactMessage(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField()
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} <{self.email}>'
