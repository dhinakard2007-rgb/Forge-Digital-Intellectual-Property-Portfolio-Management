"""
API/integration tests — IPAsset CRUD, RBAC-scoped visibility, comments,
document-token issuance, and the bulk archive/reassign action.
Run: python manage.py test api.tests.test_assets_api
"""
from django.test import TestCase
from rest_framework import status

from api.models import DocumentAccessLog, IPAsset
from api.tests.helpers import auth_client, make_admin, make_asset, make_user


class AssetListAndVisibilityTests(TestCase):
    def setUp(self):
        self.owner = make_user('assetowner')
        self.other = make_user('assetother')
        self.admin = make_admin('assetadmin')
        self.mine = make_asset(self.owner, title='Mine')
        self.theirs = make_asset(self.other, title='Theirs')

    def test_owner_sees_only_own_assets(self):
        client = auth_client(self.owner)
        resp = client.get('/api/assets/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        titles = [a['title'] for a in resp.data]
        self.assertIn('Mine', titles)
        self.assertNotIn('Theirs', titles)

    def test_admin_sees_all_assets(self):
        client = auth_client(self.admin)
        resp = client.get('/api/assets/')
        titles = [a['title'] for a in resp.data]
        self.assertIn('Mine', titles)
        self.assertIn('Theirs', titles)

    def test_owner_cannot_retrieve_someone_elses_asset(self):
        client = auth_client(self.owner)
        resp = client.get(f'/api/assets/{self.theirs.asset_id}/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class AssetCreateUpdateDeleteTests(TestCase):
    def setUp(self):
        self.owner = make_user('crudowner')
        self.other = make_user('crudother')
        self.admin = make_admin('crudadmin')

    def test_authenticated_user_can_create_asset(self):
        client = auth_client(self.owner)
        resp = client.post('/api/assets/', {
            'title': 'New Trademark', 'type': 'Trademark', 'status': 'Pending', 'jurisdiction': 'IN',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        created = IPAsset.objects.get(asset_id=resp.data['id'])
        # Ownership is always forced server-side to the caller, never client-supplied.
        self.assertEqual(created.owner_user_id, self.owner.id)

    def test_non_admin_cannot_update_own_asset(self):
        asset = make_asset(self.owner)
        client = auth_client(self.owner)
        resp = client.patch(f'/api/assets/{asset.asset_id}/', {'title': 'Hacked'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_admin_cannot_delete_own_asset(self):
        asset = make_asset(self.owner)
        client = auth_client(self.owner)
        resp = client.delete(f'/api/assets/{asset.asset_id}/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(IPAsset.objects.filter(pk=asset.pk).exists())

    def test_admin_can_update_and_delete_any_asset(self):
        asset = make_asset(self.owner)
        client = auth_client(self.admin)
        upd = client.patch(f'/api/assets/{asset.asset_id}/', {'title': 'Fixed by admin'}, format='json')
        self.assertEqual(upd.status_code, status.HTTP_200_OK)

        deleted = client.delete(f'/api/assets/{asset.asset_id}/')
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(IPAsset.objects.filter(pk=asset.pk).exists())

    def test_unauthenticated_request_rejected(self):
        from rest_framework.test import APIClient
        resp = APIClient().get('/api/assets/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class DocumentTokenTests(TestCase):
    def setUp(self):
        self.owner = make_user('doctokenowner')
        self.other = make_user('doctokenother')

    def test_document_token_requires_document_attached(self):
        asset = make_asset(self.owner)  # no document attached
        client = auth_client(self.owner)
        resp = client.get(f'/api/assets/{asset.asset_id}/document-token/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_document_token_issuance_is_logged(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        asset = make_asset(self.owner, document=SimpleUploadedFile('doc.pdf', b'%PDF-1.4 fake'))
        client = auth_client(self.owner)
        resp = client.get(f'/api/assets/{asset.asset_id}/document-token/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('token', resp.data)
        self.assertTrue(
            DocumentAccessLog.objects.filter(asset=asset, action='token_issued', user=self.owner).exists()
        )

    def test_other_user_cannot_get_token_for_someone_elses_asset(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        asset = make_asset(self.owner, document=SimpleUploadedFile('doc.pdf', b'%PDF-1.4 fake'))
        client = auth_client(self.other)
        resp = client.get(f'/api/assets/{asset.asset_id}/document-token/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class CommentsTests(TestCase):
    def setUp(self):
        self.owner = make_user('commentowner')
        self.other = make_user('commentother')
        self.admin = make_admin('commentadmin')
        self.asset = make_asset(self.owner)

    def test_owner_can_post_and_read_comments(self):
        client = auth_client(self.owner)
        post_resp = client.post(f'/api/assets/{self.asset.asset_id}/comments/', {'body': 'hello'}, format='json')
        self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)

        get_resp = client.get(f'/api/assets/{self.asset.asset_id}/comments/')
        self.assertEqual(len(get_resp.data), 1)

    def test_empty_comment_body_rejected(self):
        client = auth_client(self.owner)
        resp = client.post(f'/api/assets/{self.asset.asset_id}/comments/', {'body': '   '}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_other_user_cannot_comment_on_someone_elses_asset(self):
        client = auth_client(self.other)
        resp = client.post(f'/api/assets/{self.asset.asset_id}/comments/', {'body': 'nope'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class BulkActionTests(TestCase):
    def setUp(self):
        self.owner = make_user('bulkowner')
        self.other = make_user('bulkother')
        self.admin = make_admin('bulkadmin')
        self.a1 = make_asset(self.owner, title='A1', status='Pending')
        self.a2 = make_asset(self.owner, title='A2', status='Pending')
        self.theirs = make_asset(self.other, title='Theirs', status='Pending')

    def test_owner_can_archive_own_assets_only(self):
        client = auth_client(self.owner)
        resp = client.post('/api/assets/bulk/', {
            'action': 'archive', 'ids': [self.a1.asset_id, self.theirs.asset_id],
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['affectedCount'], 1)  # theirs is silently excluded, not an error
        self.a1.refresh_from_db()
        self.theirs.refresh_from_db()
        self.assertEqual(self.a1.status, 'Abandoned')
        self.assertEqual(self.theirs.status, 'Pending')

    def test_non_admin_cannot_reassign(self):
        client = auth_client(self.owner)
        resp = client.post('/api/assets/bulk/', {
            'action': 'reassign', 'ids': [self.a1.asset_id], 'value': self.other.id,
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_reassign(self):
        client = auth_client(self.admin)
        resp = client.post('/api/assets/bulk/', {
            'action': 'reassign', 'ids': [self.a1.asset_id], 'value': self.other.id,
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.a1.refresh_from_db()
        self.assertEqual(self.a1.owner_user_id, self.other.id)

    def test_bulk_requires_action_and_ids(self):
        client = auth_client(self.owner)
        resp = client.post('/api/assets/bulk/', {'action': 'archive', 'ids': []}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class ExpiryReminderTests(TestCase):
    def setUp(self):
        self.admin = make_admin('remindadmin')
        self.owner = make_user('remindowner')

    def test_non_admin_cannot_trigger_expiry_reminders(self):
        client = auth_client(self.owner)
        resp = client.post('/api/assets/send-expiry-reminders/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_trigger_expiry_reminders(self):
        client = auth_client(self.admin)
        resp = client.post('/api/assets/send-expiry-reminders/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('sentCount', resp.data)
