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
