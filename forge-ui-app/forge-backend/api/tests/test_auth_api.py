"""
API/integration tests — registration, login, JWT issuance, and the TOTP
2FA challenge/enable/disable flow end-to-end through real HTTP requests.
Run: python manage.py test api.tests.test_auth_api
"""
from rest_framework.test import APIClient
from rest_framework import status
from django.test import TestCase

from api import totp
from api.models import UserProfile
from api.tests.helpers import auth_client, make_user


class RegistrationTests(TestCase):
    def test_register_creates_user_and_profile(self):
        client = APIClient()
        resp = client.post('/api/register/', {
            'username': 'newperson', 'password': 'StrongPass!123', 'email': 'new@example.com',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertTrue(UserProfile.objects.filter(user__username='newperson').exists())

    def test_register_rejects_duplicate_username(self):
        make_user('dupe')
        client = APIClient()
        resp = client.post('/api/register/', {
            'username': 'dupe', 'password': 'StrongPass!123', 'email': 'dupe@example.com',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class LoginTests(TestCase):
    def setUp(self):
        self.user = make_user('loginuser')

    def test_login_success_returns_access_and_refresh(self):
        client = APIClient()
        resp = client.post('/api/token/', {'username': 'loginuser', 'password': 'StrongPass!123'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)

    def test_login_wrong_password_rejected(self):
        client = APIClient()
        resp = client.post('/api/token/', {'username': 'loginuser', 'password': 'wrong'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_unknown_username_rejected(self):
        client = APIClient()
        resp = client.post('/api/token/', {'username': 'ghost', 'password': 'anything'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_protected_endpoint_rejects_missing_token(self):
        client = APIClient()
        resp = client.get('/api/me/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_protected_endpoint_accepts_valid_token(self):
        client = auth_client(self.user)
        resp = client.get('/api/me/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class TwoFactorFlowTests(TestCase):
    def setUp(self):
        self.user = make_user('twofa_user')
        self.client_ = auth_client(self.user)

    def test_full_2fa_setup_verify_login_disable_cycle(self):
        # 1. Setup — get a secret
        setup_resp = self.client_.post('/api/2fa/setup/')
        self.assertEqual(setup_resp.status_code, status.HTTP_200_OK)
        secret = setup_resp.data['secret']
        self.assertIn('provisioningUri', setup_resp.data)

        # 2FA not enabled yet, so a normal login without an OTP still works
        plain_login = APIClient().post('/api/token/', {
            'username': 'twofa_user', 'password': 'StrongPass!123',
        }, format='json')
        self.assertEqual(plain_login.status_code, status.HTTP_200_OK)

        # 2. Verify with a real, currently-valid code -> flips is_2fa_enabled
        code = totp.totp_now(secret)
        verify_resp = self.client_.post('/api/2fa/verify/', {'otp': code}, format='json')
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(verify_resp.data['is2FAEnabled'])

        # 3. Login without OTP is now rejected but flagged as twoFactorRequired
        no_otp_login = APIClient().post('/api/token/', {
            'username': 'twofa_user', 'password': 'StrongPass!123',
        }, format='json')
        self.assertEqual(no_otp_login.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(no_otp_login.data.get('twoFactorRequired'))

        # 4. Login with a fresh valid code succeeds
        fresh_code = totp.totp_now(secret)
        with_otp_login = APIClient().post('/api/token/', {
            'username': 'twofa_user', 'password': 'StrongPass!123', 'otp': fresh_code,
        }, format='json')
        self.assertEqual(with_otp_login.status_code, status.HTTP_200_OK)
        self.assertIn('access', with_otp_login.data)

        # 5. Login with a wrong code is rejected
        bad_login = APIClient().post('/api/token/', {
            'username': 'twofa_user', 'password': 'StrongPass!123', 'otp': '000000',
        }, format='json')
        self.assertEqual(bad_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # 6. Disable requires the account password
        disable_wrong_pw = self.client_.post('/api/2fa/disable/', {'password': 'wrong'}, format='json')
        self.assertEqual(disable_wrong_pw.status_code, status.HTTP_403_FORBIDDEN)

        disable_resp = self.client_.post('/api/2fa/disable/', {'password': 'StrongPass!123'}, format='json')
        self.assertEqual(disable_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(disable_resp.data['is2FAEnabled'])

        # 7. Login without OTP works again after disabling
        after_disable_login = APIClient().post('/api/token/', {
            'username': 'twofa_user', 'password': 'StrongPass!123',
        }, format='json')
        self.assertEqual(after_disable_login.status_code, status.HTTP_200_OK)

    def test_verify_without_prior_setup_is_rejected(self):
        resp = self.client_.post('/api/2fa/verify/', {'otp': '123456'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
