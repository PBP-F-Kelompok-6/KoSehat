import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone


@override_settings(CSRF_TRUSTED_ORIGINS=['http://localhost:57093'])
class EcoSessionCsrfIntegrationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='eco_csrf_test', password='test-password')
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST='localhost:8000', HTTP_ORIGIN='http://localhost:57093')
        self.payload = {'date': timezone.localdate().isoformat(), 'reusable_bottle': False, 'save_electricity': False, 'went_shopping': False, 'reusable_bag': None, 'waste_categories': []}

    def test_preflight_and_session_csrf_for_checkin(self):
        response = self.client.options('/eco-actions/api/check-ins/', HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST', HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,x-csrftoken')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['access-control-allow-origin'], 'http://localhost:57093')
        self.assertEqual(response['access-control-allow-credentials'], 'true')
        response = self.client.post('/auth/api/login/', {'username': self.user.username, 'password': 'test-password'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('sessionid', self.client.cookies)
        self.assertIn('csrftoken', self.client.cookies)
        response = self.client.post('/eco-actions/api/check-ins/', data=json.dumps(self.payload), content_type='application/json')
        self.assertEqual(response.status_code, 403)
        response = self.client.post('/eco-actions/api/check-ins/', data=json.dumps(self.payload), content_type='application/json', HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['check_in']['total_points'], 0)

    def test_https_native_referer_and_csrf_protection(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='testserver')
        client.force_login(self.user)
        csrf = client.get('/auth/api/csrf/', secure=True).json()['csrfToken']
        args = {'data': json.dumps(self.payload), 'content_type': 'application/json', 'secure': True}
        url = '/eco-actions/api/check-ins/'
        self.assertEqual(client.post(url, HTTP_X_CSRFTOKEN=csrf, **args).status_code, 403)
        self.assertEqual(client.post(url, HTTP_REFERER='https://evil.example/', HTTP_X_CSRFTOKEN=csrf, **args).status_code, 403)
        self.assertEqual(client.post(url, HTTP_REFERER='https://testserver/', HTTP_X_CSRFTOKEN='invalid', **args).status_code, 403)
        response = client.post(url, HTTP_REFERER='https://testserver/', HTTP_X_CSRFTOKEN=csrf, **args)
        self.assertEqual(response.status_code, 201, response.content)
        detail = f"{url}{response.json()['check_in']['id']}/"
        headers = {'secure': True, 'HTTP_REFERER': 'https://testserver/', 'HTTP_X_CSRFTOKEN': csrf}
        response = client.put(detail, data=json.dumps(self.payload), content_type='application/json', **headers)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(client.delete(detail, **headers).status_code, 200)

    def test_https_web_origin_must_be_trusted_and_session_required(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='testserver')
        url = '/eco-actions/api/check-ins/'
        args = {'data': json.dumps(self.payload), 'content_type': 'application/json', 'secure': True}
        self.assertEqual(client.post(url, **args).status_code, 403)
        client.force_login(self.user)
        csrf = client.get('/auth/api/csrf/', secure=True).json()['csrfToken']
        self.assertEqual(client.post(url, HTTP_ORIGIN='https://evil.example', HTTP_X_CSRFTOKEN=csrf, **args).status_code, 403)
        with override_settings(CSRF_TRUSTED_ORIGINS=['https://app.example']):
            self.assertEqual(client.post(url, HTTP_ORIGIN='https://app.example', HTTP_X_CSRFTOKEN=csrf, **args).status_code, 201)

    @override_settings(CORS_ALLOWED_ORIGINS=['https://app.example'], CORS_ALLOWED_ORIGIN_REGEXES=[])
    def test_preflight_allows_only_configured_web_origin(self):
        client = Client(HTTP_HOST='testserver')
        headers = {'HTTP_ACCESS_CONTROL_REQUEST_METHOD': 'POST', 'HTTP_ACCESS_CONTROL_REQUEST_HEADERS': 'content-type,x-csrftoken'}
        allowed = client.options('/eco-actions/api/check-ins/', HTTP_ORIGIN='https://app.example', **headers)
        self.assertEqual(allowed['access-control-allow-origin'], 'https://app.example')
        self.assertEqual(allowed['access-control-allow-credentials'], 'true')
        denied = client.options('/eco-actions/api/check-ins/', HTTP_ORIGIN='https://evil.example', **headers)
        self.assertNotIn('access-control-allow-origin', denied)

    def test_real_login_rotates_csrf_and_token_endpoint_uses_same_session(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='testserver')
        old_token = client.get('/auth/api/csrf/', secure=True).json()['csrfToken']
        login = client.post('/auth/api/login/', {'username': 'eco_csrf_test', 'password': 'test-password'}, secure=True)
        self.assertEqual(login.status_code, 200)
        self.assertIn('sessionid', client.cookies)
        csrf = client.get('/auth/api/csrf/', secure=True).json()['csrfToken']
        url = '/eco-actions/api/check-ins/'
        args = {'data': json.dumps(self.payload), 'content_type': 'application/json', 'secure': True, 'HTTP_REFERER': 'https://testserver/'}
        self.assertEqual(client.post(url, HTTP_X_CSRFTOKEN=old_token, **args).status_code, 403)
        self.assertEqual(client.post(url, HTTP_X_CSRFTOKEN=csrf, **args).status_code, 201)
