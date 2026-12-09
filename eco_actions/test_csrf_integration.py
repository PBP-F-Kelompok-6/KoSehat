import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone


@override_settings(CSRF_TRUSTED_ORIGINS=['http://localhost:57093'])
class EcoSessionCsrfIntegrationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='eco_csrf_test', password='test-password')
        self.other = get_user_model().objects.create_user(username='eco_csrf_other', password='test-password')
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST='localhost:8000', HTTP_ORIGIN='http://localhost:57093')
        self.url = '/eco-actions/api/check-ins/'
        self.payload = {'date': timezone.localdate().isoformat(), 'reusable_bottle': False, 'save_electricity': False, 'went_shopping': False, 'reusable_bag': None, 'waste_categories': []}

    def test_preflight_and_real_session_without_csrf_token(self):
        response = self.client.options(self.url, HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST', HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,x-csrftoken')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['access-control-allow-origin'], 'http://localhost:57093')
        self.assertEqual(response['access-control-allow-credentials'], 'true')
        response = self.client.post('/auth/api/login/', {'username': self.user.username, 'password': 'test-password'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('sessionid', self.client.cookies)
        response = self.client.post(self.url, data=json.dumps(self.payload), content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['check_in']['total_points'], 0)

    def test_all_mutations_with_session_and_no_csrf(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='testserver', HTTP_ORIGIN='https://untrusted.example')
        client.force_login(self.user)
        args = {'content_type': 'application/json', 'secure': True}
        created = client.post(self.url, data=json.dumps(self.payload), **args)
        self.assertEqual(created.status_code, 201, created.content)
        detail = f"{self.url}{created.json()['check_in']['id']}/"
        self.assertEqual(client.get(detail, secure=True).status_code, 200)
        self.assertEqual(client.put(detail, data=json.dumps(self.payload), **args).status_code, 200)
        self.assertEqual(client.patch(detail, data=json.dumps({'reusable_bottle': True}), **args).status_code, 200)
        self.assertEqual(client.delete(detail, secure=True).status_code, 200)

    def test_anonymous_and_other_user_cannot_access_records(self):
        owner = Client(enforce_csrf_checks=True)
        owner.force_login(self.user)
        created = owner.post(self.url, data=json.dumps(self.payload), content_type='application/json')
        detail = f"{self.url}{created.json()['check_in']['id']}/"
        anonymous = Client(enforce_csrf_checks=True)
        self.assertEqual(anonymous.get(self.url).status_code, 403)
        self.assertEqual(anonymous.post(self.url, data=json.dumps(self.payload), content_type='application/json').status_code, 403)
        for method in ('get', 'put', 'patch', 'delete'):
            self.assertEqual(getattr(anonymous, method)(detail).status_code, 403)
        other = Client(enforce_csrf_checks=True)
        other.force_login(self.other)
        self.assertEqual(other.get(self.url).json()['check_ins'], [])
        for method in ('get', 'put', 'patch', 'delete'):
            self.assertEqual(getattr(other, method)(detail).status_code, 404)

    def test_csrf_still_enforced_outside_eco_actions(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='testserver')
        response = client.post('/auth/login/', {'username': 'missing', 'password': 'missing'}, HTTP_ORIGIN='https://untrusted.example', secure=True)
        self.assertEqual(response.status_code, 403)

    @override_settings(CORS_ALLOWED_ORIGINS=['https://app.example'], CORS_ALLOWED_ORIGIN_REGEXES=[])
    def test_preflight_allows_only_configured_web_origin(self):
        client = Client(HTTP_HOST='testserver')
        headers = {'HTTP_ACCESS_CONTROL_REQUEST_METHOD': 'POST', 'HTTP_ACCESS_CONTROL_REQUEST_HEADERS': 'content-type,x-csrftoken'}
        allowed = client.options(self.url, HTTP_ORIGIN='https://app.example', **headers)
        self.assertEqual(allowed['access-control-allow-origin'], 'https://app.example')
        self.assertEqual(allowed['access-control-allow-credentials'], 'true')
        denied = client.options(self.url, HTTP_ORIGIN='https://untrusted.example', **headers)
        self.assertNotIn('access-control-allow-origin', denied)
