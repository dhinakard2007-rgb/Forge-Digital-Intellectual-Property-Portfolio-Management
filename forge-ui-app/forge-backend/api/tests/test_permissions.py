"""
Unit tests — permission classes in isolation (no HTTP layer), so RBAC
logic is verified independent of URL routing / view wiring.
Run: python manage.py test api.tests.test_permissions
"""
from unittest.mock import MagicMock

from django.test import TestCase

from api.permissions import can_view_asset_document, get_profile, has_role
from api.tests.helpers import make_admin, make_asset, make_user


class RoleHelperTests(TestCase):
    def test_has_role_true_for_matching_role(self):
        user = make_user('attorney1', role='attorney')
        self.assertTrue(has_role(user, 'attorney', 'paralegal'))

    def test_has_role_false_for_non_matching_role(self):
        user = make_user('client2', role='client')
        self.assertFalse(has_role(user, 'attorney', 'admin'))

    def test_staff_always_has_role(self):
        admin = make_admin('admin2')
        self.assertTrue(has_role(admin, 'client'))  # staff bypasses role check entirely

    def test_get_profile_is_idempotent(self):
        user = make_user('idempotent1')
        p1 = get_profile(user)
        p2 = get_profile(user)
        self.assertEqual(p1.pk, p2.pk)


class DocumentVisibilityTests(TestCase):
    def setUp(self):
        self.owner = make_user('docowner')
        self.other = make_user('docother')
        self.admin = make_admin('docadmin')
        self.asset = make_asset(self.owner)

    def test_owner_can_view_own_document(self):
        self.assertTrue(can_view_asset_document(self.owner, self.asset))

    def test_other_user_cannot_view_document(self):
        self.assertFalse(can_view_asset_document(self.other, self.asset))

    def test_admin_can_view_any_document(self):
        self.assertTrue(can_view_asset_document(self.admin, self.asset))

    def test_anonymous_cannot_view_document(self):
        anon = MagicMock(is_authenticated=False)
        self.assertFalse(can_view_asset_document(anon, self.asset))


class IsAdminOrOwnerReadOnlyTests(TestCase):
    """Exercises has_permission/has_object_permission directly against a
    fake view, to pin down the RBAC matrix without spinning up the API."""

    def setUp(self):
        from api.permissions import IsAdminOrOwnerReadOnly
        self.perm = IsAdminOrOwnerReadOnly()
        self.owner = make_user('permowner')
        self.other = make_user('permother')
        self.admin = make_admin('permadmin')
        self.asset = make_asset(self.owner)

    def _request(self, user, method='GET'):
        req = MagicMock()
        req.user = user
        req.method = method
        return req

    def _view(self, action):
        view = MagicMock()
        view.action = action
        return view

    def test_non_admin_cannot_delete_own_asset(self):
        req = self._request(self.owner, method='DELETE')
        view = self._view('destroy')
        self.assertTrue(self.perm.has_permission(req, view))  # list-level check passes
        self.assertFalse(self.perm.has_object_permission(req, view, self.asset))

    def test_admin_can_delete_any_asset(self):
        req = self._request(self.admin, method='DELETE')
        view = self._view('destroy')
        self.assertTrue(self.perm.has_object_permission(req, view, self.asset))

    def test_owner_can_read_own_asset(self):
        req = self._request(self.owner, method='GET')
        view = self._view('retrieve')
        self.assertTrue(self.perm.has_object_permission(req, view, self.asset))

    def test_other_user_cannot_read_someone_elses_asset(self):
        req = self._request(self.other, method='GET')
        view = self._view('retrieve')
        self.assertFalse(self.perm.has_object_permission(req, view, self.asset))

    def test_owner_can_comment_on_own_asset(self):
        req = self._request(self.owner, method='POST')
        view = self._view('comments')
        self.assertTrue(self.perm.has_object_permission(req, view, self.asset))

    def test_other_user_cannot_comment_on_someone_elses_asset(self):
        req = self._request(self.other, method='POST')
        view = self._view('comments')
        self.assertFalse(self.perm.has_object_permission(req, view, self.asset))
