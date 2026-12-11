"""
Lightweight performance checks that run inside `manage.py test` with no
extra tooling (no Locust/k6 required) — they assert on response time and
query count for the endpoints most likely to be hit hard in real usage
(asset list, bulk actions). See docs/TEST_PLAN.md for the separate,
heavier Locust-based load test intended to run against a live server.

Run: python manage.py test api.tests.test_performance
"""
import time

from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection

from api.tests.helpers import auth_client, make_admin, make_asset, make_user


class AssetListPerformanceTests(TestCase):
    def setUp(self):
        self.admin = make_admin('perfadmin')
        for i in range(50):
            make_asset(self.admin, title=f'Perf asset {i}')

    def test_asset_list_responds_quickly(self):
        client = auth_client(self.admin)
        start = time.perf_counter()
        resp = client.get('/api/assets/')
        elapsed = time.perf_counter() - start
        self.assertEqual(resp.status_code, 200)
        self.assertLess(elapsed, 2.0, 'asset list took too long for 50 rows')
        self.assertEqual(len(resp.data), 50)

    def test_asset_list_does_not_have_severe_n_plus_1(self):
        """Not a strict query budget (serializer includes a couple of
        joined fields), but guards against a regression where every row
        triggers its own extra query."""
        client = auth_client(self.admin)
        with CaptureQueriesContext(connection) as ctx:
            resp = client.get('/api/assets/')
        self.assertEqual(resp.status_code, 200)
        self.assertLess(len(ctx.captured_queries), 60, 'query count scales with row count — check for N+1')


class BulkActionPerformanceTests(TestCase):
    def setUp(self):
        self.admin = make_admin('bulkperfadmin')
        self.ids = [make_asset(self.admin, title=f'Bulk {i}').asset_id for i in range(30)]

    def test_bulk_archive_completes_quickly(self):
        client = auth_client(self.admin)
        start = time.perf_counter()
        resp = client.post('/api/assets/bulk/', {'action': 'archive', 'ids': self.ids}, format='json')
        elapsed = time.perf_counter() - start
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['affectedCount'], 30)
        self.assertLess(elapsed, 2.0, 'bulk archive of 30 assets took too long')
