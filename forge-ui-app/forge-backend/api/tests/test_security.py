"""
Security tests — things a malicious or careless client might try:
RBAC bypass attempts, forged/replayed document tokens, brute-force login
throttling, and the presence of expected security headers.

Note: throttle tests use Django's cache-backed throttle classes, which
persist counters in the default cache between test methods. Each test
that exercises throttling clears the cache first so results don't depend
on test execution order.

Run: python manage.py test api.tests.test_security
"""
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from api.tests.helpers import auth_client, make_admin, make_asset, make_user


class OwnershipEscalationTests(TestCase):
    """A client can't grant itself elevated access by manipulating request
    payloads — ownership and role are always decided server-side."""

    def setUp(self):
        self.owner = make_user('secowner')
        self.attacker = make_user('secattacker')

    def test_client_cannot_set_owner_user_on_create(self):
        client = auth_client(self.attacker)
        resp = client.post('/api/assets/', {
            'title': 'Spoofed', 'type': 'Patent', 'status': 'Pending',
            'jurisdiction': 'US', 'owner_user': self.owner.id,
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        from api.models import IPAsset
        created = IPAsset.objects.get(asset_id=resp.data['id'])
        self.assertEqual(created.owner_user_id, self.attacker.id, 'owner_user must come from the token, not the body')

    def test_id_enumeration_across_owners_returns_404_not_403(self):
        """Returning 404 (not 403) for someone else's asset avoids leaking
        which asset_ids exist to an account that shouldn't see them."""
        asset = make_asset(self.owner)
        client = auth_client(self.attacker)
        resp = client.get(f'/api/assets/{asset.asset_id}/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class DocumentTokenSecurityTests(TestCase):
    def setUp(self):
        self.owner = make_user('tokowner')
        self.attacker = make_user('tokattacker')

    def test_forged_token_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        asset = make_asset(self.owner, document=SimpleUploadedFile('doc.pdf', b'%PDF-1.4 fake'))
        anon = APIClient()
        resp = anon.get(f'/api/assets/{asset.asset_id}/document/', {'token': 'not-a-real-token'})
        self.assertIn(resp.status_code, (400, 403, 404))

    def test_token_issued_for_one_asset_does_not_unlock_another(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        asset_a = make_asset(self.owner, title='A', document=SimpleUploadedFile('a.pdf', b'%PDF fake a'))
        asset_b = make_asset(self.owner, title='B', document=SimpleUploadedFile('b.pdf', b'%PDF fake b'))

        client = auth_client(self.owner)
        token_a = client.get(f'/api/assets/{asset_a.asset_id}/document-token/').data['token']

        anon = APIClient()
        resp = anon.get(f'/api/assets/{asset_b.asset_id}/document/', {'token': token_a})
        self.assertIn(resp.status_code, (400, 403, 404))


class LoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user('throttleuser')

    def test_repeated_failed_logins_are_throttled(self):
        client = APIClient()
        last_status = None
        for _ in range(10):
            resp = client.post('/api/token/', {'username': 'throttleuser', 'password': 'wrong'}, format='json')
            last_status = resp.status_code
        # After exceeding the configured login/min rate, further attempts
        # must be throttled (429), not silently allowed to keep guessing.
        self.assertEqual(last_status, status.HTTP_429_TOO_MANY_REQUESTS)

    def tearDown(self):
        cache.clear()


class SecurityHeadersTests(TestCase):
    def test_content_security_policy_header_present(self):
        client = APIClient()
        resp = client.get('/api/me/')  # 401, but headers are applied to every response
        self.assertIn('Content-Security-Policy', resp.headers)

    def test_x_frame_options_deny(self):
        client = APIClient()
        resp = client.get('/api/me/')
        self.assertEqual(resp.headers.get('X-Frame-Options'), 'DENY')

    def test_content_type_nosniff(self):
        client = APIClient()
        resp = client.get('/api/me/')
        self.assertEqual(resp.headers.get('X-Content-Type-Options'), 'nosniff')


class DataExportAndDeletionTests(TestCase):
    """GDPR-style self-service endpoints don't leak or affect other accounts."""

    def setUp(self):
        self.owner = make_user('gdprowner')
        self.other = make_user('gdprother')
        self.asset = make_asset(self.owner)
        make_asset(self.other, title='Not mine')

    def test_data_export_only_contains_own_assets(self):
        client = auth_client(self.owner)
        resp = client.get('/api/account/data-export/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        payload = resp.content.decode('utf-8')
        self.assertIn(self.asset.asset_id, payload)
        self.assertNotIn('Not mine', payload)

    def test_deletion_request_is_recorded_not_immediate(self):
        from api.models import UserProfile
        client = auth_client(self.owner)
        resp = client.post('/api/account/request-deletion/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        profile = UserProfile.objects.get(user=self.owner)
        self.assertIsNotNone(profile.deletion_requested_at)
        # Nothing is actually deleted — this only flags the account.
        from django.contrib.auth.models import User
        self.assertTrue(User.objects.filter(pk=self.owner.pk).exists())
