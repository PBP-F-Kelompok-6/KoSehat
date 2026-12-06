import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import EcoActionCheckIn


class EcoActionsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="alice", password="pw")
        self.other = get_user_model().objects.create_user(username="bob", password="pw")
        self.client.force_login(self.user)
        self.url = reverse("eco_actions:checkins")
        self.today = timezone.localdate()
        self.data = {"date": (self.today - timedelta(days=2)).isoformat(), "reusable_bottle": True, "save_electricity": True, "went_shopping": True, "reusable_bag": True, "waste_categories": ["organic", "recyclable"]}

    def post(self, data):
        return self.client.post(self.url, data=json.dumps(data), content_type="application/json")

    def create(self):
        response = self.post(self.data)
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["check_in"]

    def detail(self, pk):
        return reverse("eco_actions:checkin_detail", args=[pk])

    def test_points_calculated_on_server_and_past_allowed(self):
        self.data["total_points"] = 9999
        self.assertEqual(self.create()["total_points"], 40)
        self.data.update(date=self.today.isoformat(), reusable_bottle=False, save_electricity=False, went_shopping=False, reusable_bag=None)
        self.assertEqual(self.create()["total_points"], 10)

    def test_validation(self):
        invalid = [
            {"date": (self.today + timedelta(days=1)).isoformat()}, {"date": "not-a-date"},
            {"went_shopping": False, "reusable_bag": True}, {"went_shopping": True, "reusable_bag": None},
            {"waste_categories": ["glass"]},
            {"waste_categories": ["organic", "organic"]}, {"waste_categories": [{}]},
            {"reusable_bottle": 1}, {"save_electricity": "true"},
        ]
        for change in invalid:
            with self.subTest(change=change):
                self.assertEqual(self.post({**self.data, **change}).status_code, 400)
        data = self.data.copy()
        del data["reusable_bag"]
        self.assertEqual(self.post(data).status_code, 400)
        data["went_shopping"] = False
        self.assertEqual(self.post(data).json()["check_in"]["reusable_bag"], None)

    def test_duplicate_and_database_constraint(self):
        self.create()
        self.assertEqual(self.post(self.data).status_code, 400)
        obj = EcoActionCheckIn.objects.get(user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            EcoActionCheckIn.objects.create(user=self.user, date=obj.date, reusable_bottle=False, save_electricity=False, went_shopping=False, waste_categories=["organic"])
        self.client.force_login(self.other)
        self.assertEqual(self.post(self.data).status_code, 201)

    def test_update_recalculates_same_record_and_delete(self):
        obj = self.create()
        url = self.detail(obj["id"])
        response = self.client.patch(url, data=json.dumps({"went_shopping": False, "reusable_bag": None, "reusable_bottle": False, "total_points": 900}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["check_in"]["total_points"], 20)
        self.assertEqual(EcoActionCheckIn.objects.count(), 1)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_other_users_cannot_read_change_or_delete(self):
        obj = self.create()
        self.client.force_login(self.other)
        url = self.detail(obj["id"])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, data="{}", content_type="application/json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get(self.url).json()["check_ins"], [])
        self.assertTrue(EcoActionCheckIn.objects.filter(pk=obj["id"]).exists())

    def test_history_and_weekly_summary(self):
        monday = self.today - timedelta(days=self.today.weekday())
        self.data["date"] = monday.isoformat()
        self.create()
        self.data["date"] = (monday - timedelta(days=1)).isoformat()
        self.create()
        response = self.client.get(self.url, {"week": monday.isoformat()}).json()
        self.assertEqual(len(response["check_ins"]), 1)
        response = self.client.get(self.url, {"start_date": monday.isoformat(), "end_date": monday.isoformat()}).json()
        self.assertEqual(len(response["check_ins"]), 1)
        self.assertEqual(self.client.get(self.url, {"start_date": "bad"}).status_code, 400)
        summary = self.client.get(reverse("eco_actions:weekly_summary"), {"week": monday.isoformat()}).json()
        self.assertEqual(summary["total_points"], 40)
        self.assertEqual(summary["check_in_count"], 1)
        self.assertEqual([x["points"] for x in summary["daily_points"]], [40, 0, 0, 0, 0, 0, 0])

    def test_login_and_csrf(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, data=json.dumps(self.data), content_type="application/json").status_code, 403)

    def test_invalid_json_and_update_conflict(self):
        self.assertEqual(self.client.post(self.url, data="[1]", content_type="application/json").status_code, 400)
        first = self.create()
        self.data["date"] = self.today.isoformat()
        second = self.create()
        response = self.client.patch(self.detail(second["id"]), data=json.dumps({"date": first["date"]}), content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(EcoActionCheckIn.objects.count(), 2)

    def test_real_login_and_csrf_cookie_flow(self):
        client = Client(enforce_csrf_checks=True)
        login_url = reverse("user_profile:login")
        self.assertEqual(client.get(login_url).status_code, 200)
        csrf = client.cookies["csrftoken"].value
        response = client.post(login_url, {"username": "alice", "password": "pw", "csrfmiddlewaretoken": csrf})
        self.assertEqual(response.status_code, 302)
        self.assertIn("sessionid", client.cookies)
        self.assertEqual(client.get(self.url).status_code, 200)
        self.assertEqual(client.post(self.url, json.dumps(self.data), content_type="application/json").status_code, 403)
        csrf = client.cookies["csrftoken"].value
        response = client.post(self.url, json.dumps(self.data), content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 201, response.content)
        url = self.detail(response.json()["check_in"]["id"])
        response = client.patch(url, json.dumps({"reusable_bottle": False}), content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.delete(url, HTTP_X_CSRFTOKEN=csrf).status_code, 200)

    def test_drf_serializer_view_and_target(self):
        from rest_framework.serializers import ModelSerializer
        from rest_framework.views import APIView
        from .serializers import EcoActionCheckInSerializer
        from .views import CheckInListCreateView, WeeklySummaryView
        self.assertTrue(issubclass(EcoActionCheckInSerializer, ModelSerializer))
        self.assertTrue(issubclass(CheckInListCreateView, APIView))
        self.assertTrue(issubclass(WeeklySummaryView, APIView))
        monday = self.today - timedelta(days=self.today.weekday() + 7)
        for day in range(5):
            self.data["date"] = (monday + timedelta(days=day)).isoformat()
            self.create()
        summary = self.client.get(reverse("eco_actions:weekly_summary"), {"week": monday.isoformat()}).json()
        self.assertEqual(summary["total_points"], 200)
        self.assertEqual(summary["weekly_target"], 180)
        self.assertTrue(summary["target_reached"])
        self.assertEqual(len(summary["daily_points"]), 7)

    def test_put_without_bag_and_duplicate_error_format(self):
        first = self.create()
        duplicate = self.post(self.data)
        self.assertEqual(duplicate.json()["errors"]["date"], "Check-in pada tanggal ini sudah ada.")
        data = {**self.data, "went_shopping": False}
        del data["reusable_bag"]
        response = self.client.put(self.detail(first["id"]), json.dumps(data), content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(response.json()["check_in"]["reusable_bag"])
        self.assertEqual(response.json()["check_in"]["total_points"], 30)

    def test_breakdown_in_create_list_detail_and_update(self):
        self.data["points_breakdown"] = {"reusable_bottle": 999}
        obj = self.create()
        expected = {"reusable_bottle": 10, "save_electricity": 10, "reusable_bag": 10, "waste_sorting": 10}
        self.assertEqual(obj["points_breakdown"], expected)
        self.assertEqual(sum(expected.values()), obj["total_points"])
        url = self.detail(obj["id"])
        for result in (self.client.get(url).json()["check_in"], self.client.get(self.url).json()["check_ins"][0]):
            self.assertEqual(result["points_breakdown"], expected)
            self.assertEqual(sum(result["points_breakdown"].values()), result["total_points"])
        response = self.client.patch(url, json.dumps({"reusable_bottle": False, "went_shopping": False, "reusable_bag": None}), content_type="application/json")
        updated = response.json()["check_in"]
        self.assertEqual(updated["points_breakdown"], {"reusable_bottle": 0, "save_electricity": 10, "reusable_bag": 0, "waste_sorting": 10})
        self.assertEqual(updated["total_points"], 20)
        self.assertEqual(sum(updated["points_breakdown"].values()), updated["total_points"])
        self.assertEqual(EcoActionCheckIn.objects.get(pk=obj["id"]).total_points, 20)

    def test_breakdown_reusable_bag_false(self):
        self.data.update(reusable_bottle=False, save_electricity=False, reusable_bag=False, waste_categories=["residual"])
        obj = self.create()
        self.assertEqual(obj["points_breakdown"], {"reusable_bottle": 0, "save_electricity": 0, "reusable_bag": 0, "waste_sorting": 10})
        self.assertEqual(obj["total_points"], 10)

    def test_duplicate_contains_only_current_users_id(self):
        alice = self.create()
        self.client.force_login(self.other)
        bob = self.create()
        duplicate = self.post(self.data)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.json(), {"ok": False, "code": "duplicate_check_in", "message": "Check-in pada tanggal ini sudah ada.", "existing_check_in_id": bob["id"], "errors": {"date": "Check-in pada tanggal ini sudah ada."}})
        self.assertNotEqual(duplicate.json()["existing_check_in_id"], alice["id"])
        self.assertEqual(self.client.get(self.detail(alice["id"])).status_code, 404)
        self.data["date"] = self.today.isoformat()
        second = self.create()
        result = self.client.patch(self.detail(second["id"]), json.dumps({"date": bob["date"]}), content_type="application/json")
        self.assertEqual(result.json()["existing_check_in_id"], bob["id"])
        self.assertEqual(result.json()["code"], "duplicate_check_in")

    def test_constraint_duplicate_after_validation_uses_same_error(self):
        from .serializers import EcoActionCheckInSerializer
        existing = self.create()
        original_validate = EcoActionCheckInSerializer.validate

        def validation_before_other_request(serializer, attrs):
            # Simulate the lookup occurring before a competing transaction commits.
            with patch("django.db.models.query.QuerySet.first", return_value=None):
                return original_validate(serializer, attrs)

        with patch.object(EcoActionCheckInSerializer, "validate", validation_before_other_request):
            response = self.post(self.data)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "duplicate_check_in")
        self.assertEqual(response.json()["existing_check_in_id"], existing["id"])
        self.assertEqual(response.json()["errors"]["date"], response.json()["message"])
        self.assertEqual(EcoActionCheckIn.objects.count(), 1)

    def test_empty_waste_zero_points_and_update_summary(self):
        self.data.update(reusable_bottle=False, save_electricity=False, went_shopping=False, reusable_bag=None, waste_categories=[])
        item = self.create()
        self.assertEqual(item["total_points"], 0)
        self.assertEqual(item["points_breakdown"]["waste_sorting"], 0)
        url = self.detail(item["id"])
        summary_url = reverse("eco_actions:weekly_summary")
        response = self.client.patch(url, json.dumps({"waste_categories": ["organic", "residual"]}), content_type="application/json")
        self.assertEqual(response.json()["check_in"]["total_points"], 10)
        self.assertEqual(self.client.get(summary_url, {"week": item["date"]}).json()["total_points"], 10)
        response = self.client.patch(url, json.dumps({"waste_categories": []}), content_type="application/json")
        self.assertEqual(response.json()["check_in"]["points_breakdown"]["waste_sorting"], 0)
        self.assertEqual(response.json()["check_in"]["total_points"], 0)
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(summary_url, {"week": item["date"]}).json()["check_in_count"], 0)

    def test_unique_by_user_and_date_across_weeks(self):
        monday = self.today - timedelta(days=self.today.weekday())
        for day in [monday - timedelta(days=9), monday - timedelta(days=8), monday - timedelta(days=1)]:
            self.data["date"] = day.isoformat()
            self.assertEqual(self.post(self.data).status_code, 201)
        response = self.post(self.data)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "duplicate_check_in")
        self.client.force_login(self.other)
        self.assertEqual(self.post(self.data).status_code, 201)

    def test_model_full_clean_accepts_empty_waste(self):
        checkin = EcoActionCheckIn(user=self.user, date=self.today, reusable_bottle=False, save_electricity=False, went_shopping=False, reusable_bag=None, waste_categories=[])
        checkin.full_clean()
