from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Department, Employee, LeaveRequest


class HRMSCoreTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("hradmin", password="TestPassword123!")
        self.department = Department.objects.create(name="Operations")
        self.employee = Employee.objects.create(
            employee_id="EMP001",
            first_name="Asha",
            last_name="Patil",
            email="asha@example.com",
            department=self.department,
            date_of_joining=date(2026, 1, 1),
        )

    def test_login_protects_dashboard(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_authenticated_dashboard_loads(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome back")

    def test_leave_overlap_is_rejected(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type="Casual",
            start_date=date(2026, 12, 20),
            end_date=date(2026, 12, 22),
            reason="Existing leave",
            status="Approved",
        )
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.post(reverse("leaves"), {
            "employee": self.employee.pk,
            "leave_type": "Sick",
            "start_date": "2026-12-21",
            "end_date": "2026-12-23",
            "reason": "Medical leave",
        })
        self.assertContains(response, "already has a pending or approved leave")
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_csv_employee_export(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("export_report", args=["employees"]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertContains(response, "EMP001")

    def test_all_hrms_pages_load_for_authenticated_user(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        route_names = [
            "dashboard",
            "employees",
            "employee_add",
            "departments",
            "attendance",
            "leaves",
            "leave_balances",
            "payroll",
            "holidays",
            "reports",
        ]
        for route_name in route_names:
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)

    def test_new_hrms_pages_load_for_authenticated_user(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        for route_name in ("attendance_calendar", "attendance_corrections", "finance", "notifications"):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)

    def test_clock_in_and_out_actions(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        check_in = self.client.post(reverse("clock_action", args=["check-in"]), {
            "latitude": "18.5204",
            "longitude": "73.8567",
            "location": "Pune",
        })
        self.assertEqual(check_in.status_code, 200)
        self.assertTrue(check_in.json()["success"])
        check_out = self.client.post(reverse("clock_action", args=["check-out"]))
        self.assertEqual(check_out.status_code, 200)
        self.assertTrue(check_out.json()["success"])

    def test_clock_in_saves_work_location_and_live_status(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.post(reverse("clock_action", args=["check-in"]), {
            "work_mode": "Out of office",
            "latitude": "18.5204",
            "longitude": "73.8567",
            "location": "Pune",
        })
        self.assertTrue(response.json()["success"])
        live = self.client.get(reverse("dashboard_live_data"))
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.json()["work_mode"], "Out of office")
        self.assertGreaterEqual(live.json()["outside_present"], 1)

    def test_multiple_check_in_and_check_out_sessions_per_day(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        first_in = self.client.post(reverse("clock_action", args=["check-in"]), {"work_mode": "In office"})
        first_out = self.client.post(reverse("clock_action", args=["check-out"]))
        second_in = self.client.post(reverse("clock_action", args=["check-in"]), {"work_mode": "Out of office"})
        second_out = self.client.post(reverse("clock_action", args=["check-out"]))
        self.assertTrue(first_in.json()["success"])
        self.assertTrue(first_out.json()["success"])
        self.assertTrue(second_in.json()["success"])
        self.assertTrue(second_out.json()["success"])
        live = self.client.get(reverse("dashboard_live_data"))
        self.assertFalse(live.json()["active_clock"])
