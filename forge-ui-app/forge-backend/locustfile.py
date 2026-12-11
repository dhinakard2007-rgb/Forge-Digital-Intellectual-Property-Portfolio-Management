"""
Locust load test for the Forge IP Portfolio API.

This is a separate, optional tool from the Django test suite in
api/tests/ — it exercises a *running* server over real HTTP to measure
throughput/latency under concurrent load, rather than checking
correctness. It requires `pip install locust` and a running backend.

Usage:
    pip install locust
    python manage.py runserver
    locust -f locustfile.py --host=http://localhost:8000

Then open http://localhost:8089 to set concurrent users and start the run.
"""
import random

from locust import HttpUser, task, between


class ForgeUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        # Register a throwaway account (or reuse creds via env vars) then
        # log in to get a JWT for the rest of the session's requests.
        self.username = f'loadtest_{random.randint(100000, 999999)}'
        self.password = 'LoadTest!12345'
        self.client.post('/api/register/', json={
            'username': self.username, 'password': self.password, 'email': f'{self.username}@example.com',
        })
        resp = self.client.post('/api/token/', json={'username': self.username, 'password': self.password})
        token = resp.json().get('access', '')
        self.headers = {'Authorization': f'Bearer {token}'}

    @task(5)
    def list_assets(self):
        self.client.get('/api/assets/', headers=self.headers, name='/api/assets/ [list]')

    @task(2)
    def create_asset(self):
        self.client.post('/api/assets/', json={
            'title': 'Load test asset', 'type': 'Patent', 'status': 'Pending', 'jurisdiction': 'US',
        }, headers=self.headers, name='/api/assets/ [create]')

    @task(1)
    def me(self):
        self.client.get('/api/me/', headers=self.headers, name='/api/me/')

    @task(1)
    def notifications(self):
        self.client.get('/api/notifications/', headers=self.headers, name='/api/notifications/')
