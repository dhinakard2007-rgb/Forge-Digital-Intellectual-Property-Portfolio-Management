"""
Unit tests — model-level validation and business rules.
Run: python manage.py test api.tests.test_models
"""
from datetime import date, timedelta

from django.test import TestCase

from api.models import Comment, DocumentAccessLog, IPAsset, Notification, UserProfile
from api.tests.helpers import make_admin, make_asset, make_user


class IPAssetModelTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner1')

    def test_asset_id_auto_generated_sequentially(self):
        first = make_asset(self.owner)
        second = make_asset(self.owner, title='Second')
        self.assertTrue(first.asset_id.startswith('IP-'))
        self.assertNotEqual(first.asset_id, second.asset_id)

    def test_asset_id_not_overwritten_if_already_set(self):
        asset = IPAsset.objects.create(
            asset_id='IP-9999', title='Custom', type='Trademark', status='Granted',
            jurisdiction='EU', owner_user=self.owner,
        )
        self.assertEqual(asset.asset_id, 'IP-9999')

    def test_str_representation(self):
        asset = make_asset(self.owner, title='My Widget')
        self.assertIn('My Widget', str(asset))
        self.assertIn(asset.asset_id, str(asset))

    def test_changing_expiry_date_clears_reminder_flag(self):
        from django.utils import timezone
        asset = make_asset(self.owner, expiry_date=date.today() + timedelta(days=3))
        asset.expiry_reminder_sent_at = timezone.now()
        asset.save()
        asset.refresh_from_db()
        self.assertIsNotNone(asset.expiry_reminder_sent_at)

        asset.expiry_date = date.today() + timedelta(days=30)
        asset.save()
        asset.refresh_from_db()
        self.assertIsNone(asset.expiry_reminder_sent_at, 'reminder flag must reset when expiry changes')

    def test_saving_without_changing_expiry_keeps_reminder_flag(self):
        from django.utils import timezone
        asset = make_asset(self.owner, expiry_date=date.today() + timedelta(days=3))
        asset.expiry_reminder_sent_at = timezone.now()
        asset.save()

        asset.title = 'Renamed but same expiry'
        asset.save()
        asset.refresh_from_db()
        self.assertIsNotNone(asset.expiry_reminder_sent_at)

    def test_ordering_is_newest_first(self):
        older = make_asset(self.owner, title='Older')
        newer = make_asset(self.owner, title='Newer')
        ids = list(IPAsset.objects.values_list('id', flat=True))
        self.assertEqual(ids[0], newer.id)
        self.assertEqual(ids[-1], older.id)


class UserProfileModelTests(TestCase):
    def test_profile_defaults(self):
        user = make_user('plainuser', role='client')
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.role, 'client')
        self.assertFalse(profile.is_2fa_enabled)
        self.assertEqual(profile.totp_secret, '')

    def test_admin_helper_sets_staff_and_role(self):
        admin = make_admin('adminuser')
        self.assertTrue(admin.is_staff)
        self.assertEqual(UserProfile.objects.get(user=admin).role, 'admin')


class DocumentAccessLogModelTests(TestCase):
    def test_str_with_and_without_user(self):
        owner = make_user('owner2')
        asset = make_asset(owner)
        log = DocumentAccessLog.objects.create(asset=asset, user=owner, action='viewed')
        self.assertIn('viewed', str(log))

        anon_log = DocumentAccessLog.objects.create(asset=asset, user=None, action='denied')
        self.assertIn('unknown', str(anon_log))


class NotificationAndCommentModelTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner3')
        self.asset = make_asset(self.owner)

    def test_notification_ordering_newest_first(self):
        n1 = Notification.objects.create(user=self.owner, type='system', message='first')
        n2 = Notification.objects.create(user=self.owner, type='system', message='second')
        ids = list(Notification.objects.values_list('id', flat=True))
        self.assertEqual(ids[0], n2.id)

    def test_comment_ordering_oldest_first(self):
        c1 = Comment.objects.create(asset=self.asset, user=self.owner, body='first')
        c2 = Comment.objects.create(asset=self.asset, user=self.owner, body='second')
        ids = list(Comment.objects.filter(asset=self.asset).values_list('id', flat=True))
        self.assertEqual(ids[0], c1.id)
