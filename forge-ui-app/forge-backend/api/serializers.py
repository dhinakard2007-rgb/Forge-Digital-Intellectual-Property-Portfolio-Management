from django.contrib.auth.models import User
from rest_framework import serializers
from .models import (
    IPAsset, ContactMessage, DocumentAccessLog,
    UserProfile, Notification, Comment,
)


class IPAssetSerializer(serializers.ModelSerializer):
    # Field names here match src/data/sampleAssets.js on the frontend exactly,
    # so the React app can consume this API with no reshaping required.
    id = serializers.CharField(source='asset_id', required=False, allow_blank=True)
    applicationNumber = serializers.CharField(source='application_number', required=False, allow_blank=True)
    filingDate = serializers.DateField(source='filing_date', required=False, allow_null=True)
    registrationDate = serializers.DateField(source='registration_date', required=False, allow_null=True)
    expiryDate = serializers.DateField(source='expiry_date', required=False, allow_null=True)
    # Read-only — who actually uploaded this asset. Set server-side from the
    # authenticated request, never accepted from the client.
    uploadedBy = serializers.CharField(source='owner_user.username', read_only=True, default=None)
    # Soft-copy document (PDF/DOC/image scan of the patent, trademark, etc.).
    # Write-only: accepted on upload, but never echoed back as a raw path/URL.
    # There is no direct /media/ route for it — the only way to actually see
    # the file is through the short-lived signed-token endpoint below, which
    # re-checks ownership/admin status on every single view.
    document = serializers.FileField(required=False, allow_null=True, write_only=True)
    hasDocument = serializers.SerializerMethodField()
    expiryReminderSentAt = serializers.DateTimeField(source='expiry_reminder_sent_at', read_only=True)

    class Meta:
        model = IPAsset
        fields = [
            'id', 'title', 'type', 'status', 'jurisdiction',
            'applicationNumber', 'owner', 'uploadedBy',
            'filingDate', 'registrationDate', 'expiryDate',
            'description', 'document', 'hasDocument',
            'expiryReminderSentAt',
        ]

    def get_hasDocument(self, obj):
        return bool(obj.document)

    def create(self, validated_data):
        # Let the model auto-generate asset_id if the frontend didn't send one.
        validated_data.pop('asset_id', None)
        return IPAsset.objects.create(**validated_data)


class DocumentAccessLogSerializer(serializers.ModelSerializer):
    assetId = serializers.CharField(source='asset.asset_id', read_only=True)
    assetTitle = serializers.CharField(source='asset.title', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True, default='(deleted user)')
    accessedAt = serializers.DateTimeField(source='accessed_at', read_only=True)
    ipAddress = serializers.CharField(source='ip_address', read_only=True)

    class Meta:
        model = DocumentAccessLog
        fields = ['id', 'assetId', 'assetTitle', 'username', 'action', 'ipAddress', 'accessedAt']


class RegisterSerializer(serializers.ModelSerializer):
    """
    Public "create account" form on the frontend posts here. Always creates
    a regular (non-admin) client account — is_staff/is_superuser can't be
    set from this endpoint.

    acceptedTerms is required (GDPR/compliance: we record *that* and *when*
    someone agreed, not just that they clicked past a checkbox silently).
    """
    password = serializers.CharField(write_only=True, min_length=6)
    confirmPassword = serializers.CharField(write_only=True, min_length=6)
    acceptedTerms = serializers.BooleanField(write_only=True, default=False)
    id = serializers.IntegerField(source='pk', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'confirmPassword', 'acceptedTerms']

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('That username is already taken.')
        return value

    def validate(self, data):
        if data['password'] != data['confirmPassword']:
            raise serializers.ValidationError({'confirmPassword': "Passwords don't match."})
        if not data.get('acceptedTerms'):
            raise serializers.ValidationError({'acceptedTerms': 'You must accept the Terms to create an account.'})
        return data

    def create(self, validated_data):
        from django.utils import timezone
        validated_data.pop('confirmPassword', None)
        validated_data.pop('acceptedTerms', None)
        password = validated_data.pop('password')
        user = User.objects.create_user(password=password, **validated_data)
        UserProfile.objects.update_or_create(
            user=user,
            defaults={'terms_accepted_at': timezone.now(), 'terms_version': 'v1'},
        )
        return user


class MeSerializer(serializers.ModelSerializer):
    isAdmin = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    is2FAEnabled = serializers.SerializerMethodField()
    termsAcceptedAt = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['username', 'email', 'isAdmin', 'role', 'is2FAEnabled', 'termsAcceptedAt']

    def get_isAdmin(self, obj):
        return bool(obj.is_staff or obj.is_superuser)

    def get_role(self, obj):
        if obj.is_staff or obj.is_superuser:
            return 'admin'
        profile = getattr(obj, 'profile', None)
        return profile.role if profile else 'client'

    def get_is2FAEnabled(self, obj):
        profile = getattr(obj, 'profile', None)
        return bool(profile and profile.is_2fa_enabled)

    def get_termsAcceptedAt(self, obj):
        profile = getattr(obj, 'profile', None)
        return profile.terms_accepted_at if profile else None


class NotificationSerializer(serializers.ModelSerializer):
    assetId = serializers.CharField(source='asset.asset_id', read_only=True, default=None)
    isRead = serializers.BooleanField(source='is_read')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'type', 'message', 'assetId', 'isRead', 'createdAt']


class CommentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Comment
        fields = ['id', 'username', 'body', 'createdAt']


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'message', 'created_at']
        read_only_fields = ['created_at']
