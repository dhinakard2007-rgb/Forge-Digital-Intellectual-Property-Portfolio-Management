"""
Shared helpers for the api test suite. Keeping user/asset creation in one
place means every test module builds fixtures the same way, and a schema
change only needs to be fixed here.
"""
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from api.models import IPAsset, UserProfile


def make_user(username='client1', password='StrongPass!123', role='client', staff=False):
    user = User.objects.create_user(username=username, password=password, email=f'{username}@example.com')
    user.is_staff = staff
    user.save(update_fields=['is_staff'])
    UserProfile.objects.update_or_create(user=user, defaults={'role': role})
    return user


def make_admin(username='admin1', password='StrongPass!123'):
    return make_user(username=username, password=password, role='admin', staff=True)


def make_asset(owner, **kwargs):
    defaults = dict(
        title='Sample Patent',
        type='Patent',
        status='Pending',
        jurisdiction='US',
        owner_user=owner,
    )
    defaults.update(kwargs)
    return IPAsset.objects.create(**defaults)


def auth_client(user):
    """An APIClient with a real JWT access token attached, obtained the same
    way the frontend does — through /api/token/ — so tests exercise the
    real LoginView instead of forging a token by hand."""
    client = APIClient()
    resp = client.post('/api/token/', {'username': user.username, 'password': 'StrongPass!123'}, format='json')
    assert resp.status_code == 200, resp.data
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp.data["access"]}')
    return client
