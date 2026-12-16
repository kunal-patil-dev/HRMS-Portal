from datetime import date, datetime, time
from decimal import Decimal
import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    AuditLog,
    Attendance,
    AttendanceCorrection,
    AttendanceSession,
    Department,
    Employee,
    LeaveRequest,
    Payroll,
)


class HRMSCoreTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "hradmin",
            email="hradmin@example.com",
            password="TestPassword123!",
        )
        self.department = Department.objects.create(name="Operations")
        self.employee = Employee.objects.create(
            employee_id="EMP001",
            first_name="Asha",
            last_name="Patil",
            email="asha@example.com",
            department=self.department,
            date_of_joining=date(2026, 1, 1),
            user=self.user,
        )

    def test_login_protects_dashboard(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_login_accepts_email_case_insensitively(self):
        response = self.client.post(reverse("login"), {
            "username": "HRADMIN@EXAMPLE.COM",
            "password": "TestPassword123!",
        })
        self.assertRedirects(response, reverse("dashboard"))

    def test_login_shows_password_toggle_and_reset_link(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "data-toggle-password")
        self.assertContains(response, reverse("password_reset"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_flow_updates_password(self):
        response = self.client.post(reverse("password_reset"), {"email": self.user.email})
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"http://testserver(/password-reset/\S+)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        response = self.client.get(match.group(1), follow=True)
        self.assertEqual(response.status_code, 200)
        confirm_path = response.redirect_chain[-1][0]
        response = self.client.post(confirm_path, {
            "new_password1": "NewPassphrase!486",
            "new_password2": "NewPassphrase!486",
        })
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewPassphrase!486"))

    def test_authenticated_dashboard_loads(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome back")
        self.assertContains(response, 'data-clock-action="check-in"')
        self.assertContains(response, 'data-clock-action="check-out"')
        self.assertNotContains(response, "VALUATION & CONSULTANCY")
        self.assertEqual(self.client.get("/consultancy/").status_code, 404)
        self.assertEqual(self.client.get("/about-mauli/").status_code, 404)

    def test_attendance_page_shows_clock_controls(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("attendance"))
        self.assertContains(response, 'data-clock-action="check-in"')
        self.assertContains(response, 'data-clock-action="check-out"')

    def test_manual_attendance_entry_calculates_working_time_and_policy_flags(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.login(username="hradmin", password="TestPassword123!")
        today = timezone.localdate()
        response = self.client.post(reverse("attendance"), {
            "employee": self.employee.pk,
            "date": today.isoformat(),
            "status": "Present",
            "check_in": "08:30",
            "check_out": "17:59",
            "remarks": "",
        })
        self.assertEqual(response.status_code, 302)
        attendance = Attendance.objects.get(employee=self.employee, date=today)
        self.assertEqual(attendance.working_minutes, 569)
        self.assertTrue(attendance.is_early_checkout)
        self.assertEqual(attendance.sessions.count(), 1)

    def test_staff_can_correct_late_attendance_and_late_flag_recalculates(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.login(username="hradmin", password="TestPassword123!")
        today = timezone.localdate()
        check_in_at = timezone.make_aware(datetime.combine(today, time(9, 20)))
        check_out_at = timezone.make_aware(datetime.combine(today, time(18, 0)))
        attendance = Attendance.objects.create(
            employee=self.employee,
            date=today,
            status="Absent",
            check_in=time(9, 20),
            check_out=time(18, 0),
            check_in_at=check_in_at,
            check_out_at=check_out_at,
            is_late=True,
        )
        session = AttendanceSession.objects.create(
            attendance=attendance,
            check_in_at=check_in_at,
            check_out_at=check_out_at,
        )

        response = self.client.post(reverse("attendance_record_edit", args=[attendance.pk]), {
            "status": "Present",
            "check_in": "09:05",
            "check_out": "18:00",
            "remarks": "Corrected from approved source",
            "adjustment_note": "Verified the original punch time",
        })

        self.assertRedirects(response, reverse("attendance"))
        attendance.refresh_from_db()
        session.refresh_from_db()
        self.assertEqual(attendance.status, "Present")
        self.assertFalse(attendance.is_late)
        self.assertEqual(attendance.check_in, time(9, 5))
        self.assertEqual(session.check_in_at, timezone.make_aware(datetime.combine(today, time(9, 5))))
        self.assertEqual(attendance.working_minutes, 535)
        self.assertTrue(AuditLog.objects.filter(action="Attendance adjusted").exists())

    def test_admin_attendance_list_includes_all_employees_and_edit_controls(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        other_employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        first_record = Attendance.objects.create(employee=self.employee, date=timezone.localdate(), status="Absent")
        Attendance.objects.create(employee=other_employee, date=timezone.localdate(), status="Absent")
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.get(reverse("attendance"))

        self.assertContains(response, "All employee attendance records (2)")
        self.assertContains(response, "Asha Patil")
        self.assertContains(response, "Ravi Deshmukh")
        self.assertContains(response, reverse("attendance_record_edit", args=[first_record.pk]))

    def test_non_staff_cannot_edit_attendance_records(self):
        attendance = Attendance.objects.create(employee=self.employee, date=timezone.localdate())
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.get(reverse("attendance_record_edit", args=[attendance.pk]))

        self.assertEqual(response.status_code, 403)

    def test_non_superuser_cannot_approve_attendance_corrections(self):
        attendance = Attendance.objects.create(employee=self.employee, date=timezone.localdate())
        correction = AttendanceCorrection.objects.create(
            employee=self.employee,
            attendance=attendance,
            requested_check_in=timezone.now(),
            reason="Correct missed punch",
        )
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.post(
            reverse("correction_decision", args=[correction.pk, "Approved"])
        )

        self.assertEqual(response.status_code, 403)
        correction.refresh_from_db()
        self.assertEqual(correction.status, "Pending")

    def test_staff_can_create_login_linked_to_employee(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        self.client.login(username="hradmin", password="TestPassword123!")
        create_form = self.client.get(reverse("employee_login_create", args=[employee.pk]))
        self.assertEqual(create_form.status_code, 200)
        self.assertContains(create_form, "Create login")
        response = self.client.post(reverse("employee_login_create", args=[employee.pk]), {
            "username": "ravi@example.com",
            "password1": "TempPassword!456",
            "password2": "TempPassword!456",
        })
        self.assertRedirects(response, reverse("employee_detail", args=[employee.pk]))
        employee.refresh_from_db()
        self.assertIsNotNone(employee.user)
        self.assertEqual(employee.user.email, employee.email)
        self.assertFalse(employee.user.is_staff)
        self.assertTrue(employee.user.check_password("TempPassword!456"))

        employee_client = Client()
        self.assertTrue(employee_client.login(
            username="ravi@example.com",
            password="TempPassword!456",
        ))
        clock_response = employee_client.post(reverse("clock_action", args=["check-in"]))
        self.assertTrue(clock_response.json()["success"])
        self.assertTrue(Attendance.objects.filter(employee=employee).exists())

    def test_non_staff_cannot_create_employee_login(self):
        employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("employee_login_create", args=[employee.pk]))
        self.assertEqual(response.status_code, 403)

    def test_employee_cannot_manually_create_attendance(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.post(reverse("attendance"), {
            "employee": self.employee.pk,
            "date": timezone.localdate().isoformat(),
            "status": "Present",
            "check_in": "09:00",
            "check_out": "",
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Attendance.objects.filter(employee=self.employee).exists())

    def test_each_employee_only_sees_and_records_their_own_attendance(self):
        other_user = get_user_model().objects.create_user(
            "ravi",
            email="ravi@example.com",
            password="OtherPassword!456",
        )
        other_employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
            user=other_user,
        )
        first_client = Client()
        second_client = Client()
        first_client.force_login(self.user)
        second_client.force_login(other_user)
        for client in (first_client, second_client):
            response = client.post(reverse("clock_action", args=["check-in"]))
            self.assertTrue(response.json()["success"])

        self.assertEqual(
            set(Attendance.objects.filter(date=timezone.localdate()).values_list("employee_id", flat=True)),
            {self.employee.pk, other_employee.pk},
        )
        first_dashboard = first_client.get(reverse("dashboard"))
        second_dashboard = second_client.get(reverse("dashboard"))
        self.assertEqual(first_dashboard.context["employee"], self.employee)
        self.assertEqual(second_dashboard.context["employee"], other_employee)
        self.assertNotContains(first_dashboard, "Today's team attendance")
        first_history = first_client.get(reverse("attendance"))
        second_history = second_client.get(reverse("attendance"))
        self.assertContains(first_history, "Asha Patil")
        self.assertNotContains(first_history, "Ravi Deshmukh")
        self.assertContains(second_history, "Ravi Deshmukh")
        self.assertNotContains(second_history, "Asha Patil")
        first_export = first_client.get(reverse("export_report", args=["attendance"]))
        self.assertContains(first_export, "Asha Patil")
        self.assertNotContains(first_export, "Ravi Deshmukh")
        self.assertEqual(
            first_client.get(reverse("employee_detail", args=[other_employee.pk])).status_code,
            404,
        )

    def test_staff_dashboard_shows_team_attendance(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        Attendance.objects.create(
            employee=self.employee,
            date=timezone.localdate(),
            check_in=time(9, 0),
        )
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Today's team attendance")
        self.assertContains(response, "Asha Patil")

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

    def test_employee_can_download_only_their_own_pdf_payslip(self):
        payroll = Payroll.objects.create(
            employee=self.employee,
            month=1,
            year=2026,
            basic="50000.00",
            allowances="2500.00",
            deductions="1000.00",
        )
        other_employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        other_payroll = Payroll.objects.create(
            employee=other_employee,
            month=1,
            year=2026,
            basic="60000.00",
        )
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.get(reverse("payslip_download", args=[payroll.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertEqual(
            self.client.get(reverse("payslip_download", args=[other_payroll.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("payslip", args=[other_payroll.pk])).status_code,
            404,
        )

    def test_employee_payroll_lists_only_own_records_and_hides_mutations(self):
        payroll_year = timezone.localdate().year
        own_payroll = Payroll.objects.create(
            employee=self.employee,
            month=1,
            year=payroll_year,
            basic="50000.00",
        )
        other_employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        Payroll.objects.create(
            employee=other_employee,
            month=1,
            year=payroll_year,
            basic="60000.00",
        )
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.get(reverse("payroll"))
        self.assertContains(response, "Asha Patil")
        self.assertNotContains(response, "Ravi Deshmukh")
        self.assertContains(response, reverse("payslip_download", args=[own_payroll.pk]))

        report_response = self.client.get(reverse("reports"))
        summaries = list(report_response.context["payroll_summary"])
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["gross"], Decimal("50000.00"))
        payroll_export = self.client.get(reverse("export_report", args=["payroll"]))
        export_text = payroll_export.content.decode()
        self.assertIn("Asha Patil", export_text)
        self.assertNotIn("Ravi Deshmukh", export_text)

        mutation = self.client.post(reverse("payroll_toggle_paid", args=[own_payroll.pk]))
        self.assertEqual(mutation.status_code, 403)
        own_payroll.refresh_from_db()
        self.assertFalse(own_payroll.paid)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_staff_can_view_and_toggle_any_employee_payroll(self):
        other_employee = Employee.objects.create(
            employee_id="EMP002",
            first_name="Ravi",
            last_name="Deshmukh",
            email="ravi@example.com",
            department=self.department,
            date_of_joining=date(2026, 2, 1),
        )
        payroll = Payroll.objects.create(
            employee=other_employee,
            month=1,
            year=timezone.localdate().year,
            basic="60000.00",
        )
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.login(username="hradmin", password="TestPassword123!")

        response = self.client.get(reverse("payroll"))
        self.assertContains(response, "Create payroll record")
        self.assertContains(response, "Ravi Deshmukh")
        self.assertContains(response, "Asha Patil")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("payroll_toggle_paid", args=[payroll.pk]))

        self.assertRedirects(response, reverse("payroll"))
        payroll.refresh_from_db()
        self.assertTrue(payroll.paid)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [other_employee.email])

    def test_unlinked_employee_account_does_not_see_finance_payslips(self):
        Payroll.objects.create(
            employee=self.employee,
            month=1,
            year=2026,
            basic="50000.00",
        )
        unlinked_user = get_user_model().objects.create_user(
            "unlinked",
            email="unlinked@example.com",
            password="UnlinkedPassword!456",
        )
        self.client.force_login(unlinked_user)

        response = self.client.get(reverse("finance"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "50000.00")
        payroll_export = self.client.get(reverse("export_report", args=["payroll"]))
        self.assertNotIn("Asha Patil", payroll_export.content.decode())
        self.assertFalse(response.context["payroll"].exists())

    def test_theme_picker_is_available_in_authenticated_app(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-theme-select')
        for theme in ("cyan", "blue", "violet", "emerald"):
            with self.subTest(theme=theme):
                self.assertContains(response, f'<option value="{theme}">')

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

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_attendance_audit_emails_affected_employee_after_commit(self):
        self.client.login(username="hradmin", password="TestPassword123!")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("clock_action", args=["check-in"]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.employee.email])
        self.assertIn("Attendance check-in", mail.outbox[0].subject)
        self.assertIn("Asha Patil", mail.outbox[0].body)

    def test_invalid_clock_transitions_do_not_create_attendance(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        for action in ("check-out", "break-start", "break-end"):
            with self.subTest(action=action):
                response = self.client.post(reverse("clock_action", args=[action]))
                self.assertEqual(response.status_code, 409)
                self.assertFalse(response.json()["success"])
                self.assertFalse(Attendance.objects.filter(employee=self.employee).exists())

        unknown_action = self.client.post(reverse("clock_action", args=["pause"]))
        self.assertEqual(unknown_action.status_code, 400)
        self.assertFalse(Attendance.objects.filter(employee=self.employee).exists())

        invalid_work_mode = self.client.post(
            reverse("clock_action", args=["check-in"]),
            {"work_mode": "Somewhere else"},
        )
        self.assertEqual(invalid_work_mode.status_code, 400)
        self.assertFalse(Attendance.objects.filter(employee=self.employee).exists())

    def test_duplicate_checkin_is_rejected_without_opening_another_session(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        first_check_in = self.client.post(reverse("clock_action", args=["check-in"]))
        duplicate_check_in = self.client.post(reverse("clock_action", args=["check-in"]))

        self.assertTrue(first_check_in.json()["success"])
        self.assertEqual(duplicate_check_in.status_code, 409)
        self.assertFalse(duplicate_check_in.json()["success"])
        self.assertEqual(AttendanceSession.objects.filter(attendance__employee=self.employee).count(), 1)

    def test_checkout_finishes_an_active_break_and_deducts_its_duration(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        today = timezone.localdate()
        at_local_time = lambda hour, minute: timezone.make_aware(
            datetime.combine(today, time(hour, minute))
        )

        with patch("hrms.views.timezone.now") as mocked_now:
            mocked_now.return_value = at_local_time(9, 0)
            self.client.post(reverse("clock_action", args=["check-in"]))
            mocked_now.return_value = at_local_time(12, 0)
            self.client.post(reverse("clock_action", args=["break-start"]))
            mocked_now.return_value = at_local_time(12, 15)
            checkout = self.client.post(reverse("clock_action", args=["check-out"]))

        self.assertTrue(checkout.json()["success"])
        session = AttendanceSession.objects.get(attendance__employee=self.employee)
        attendance = session.attendance
        self.assertEqual(session.break_minutes, 15)
        self.assertEqual(session.break_end_at, session.check_out_at)
        self.assertEqual(attendance.working_minutes, 180)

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
        self.assertTrue(live.json()["has_employee"])
        self.assertGreaterEqual(live.json()["outside_present"], 1)
        checkout = self.client.post(reverse("clock_action", args=["check-out"]), {
            "latitude": "18.5210",
            "longitude": "73.8570",
            "location": "Outdoor site",
        })
        self.assertTrue(checkout.json()["success"])
        session = AttendanceSession.objects.get(attendance__employee=self.employee)
        self.assertEqual(session.check_in_location, "Pune")
        self.assertEqual(session.check_out_location, "Outdoor site")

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

    def test_attendance_marks_late_after_cutoff_and_preserves_first_checkin(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        today = timezone.localdate()
        at_local_time = lambda hour, minute, second=0: timezone.make_aware(
            datetime.combine(today, time(hour, minute, second))
        )
        with patch("hrms.views.timezone.now") as mocked_now:
            mocked_now.return_value = at_local_time(9, 10)
            response = self.client.post(reverse("clock_action", args=["check-in"]))
            self.assertTrue(response.json()["success"])
            attendance = Attendance.objects.get(employee=self.employee, date=today)
            self.assertFalse(attendance.is_late)

            mocked_now.return_value = at_local_time(10, 0)
            self.client.post(reverse("clock_action", args=["check-out"]))
            mocked_now.return_value = at_local_time(10, 30)
            self.client.post(reverse("clock_action", args=["check-in"]))
            attendance.refresh_from_db()
            self.assertFalse(attendance.is_late)
            self.assertEqual(attendance.check_in, time(9, 10))
            attendance.delete()
            mocked_now.return_value = at_local_time(9, 10, 1)
            response = self.client.post(reverse("clock_action", args=["check-in"]))
            self.assertTrue(response.json()["success"])
            self.assertTrue(Attendance.objects.get(employee=self.employee, date=today).is_late)

    def test_punches_are_not_blocked_outside_shift_and_early_checkout_is_flagged(self):
        self.client.login(username="hradmin", password="TestPassword123!")
        today = timezone.localdate()
        at_local_time = lambda hour, minute: timezone.make_aware(
            datetime.combine(today, time(hour, minute))
        )
        with patch("hrms.views.timezone.now") as mocked_now:
            mocked_now.return_value = at_local_time(23, 0)
            check_in = self.client.post(reverse("clock_action", args=["check-in"]))
            self.assertEqual(check_in.status_code, 200)
            self.assertTrue(check_in.json()["success"])
            mocked_now.return_value = at_local_time(23, 10)
            check_out = self.client.post(reverse("clock_action", args=["check-out"]))
            self.assertTrue(check_out.json()["success"])
        attendance = Attendance.objects.get(employee=self.employee, date=today)
        self.assertFalse(attendance.is_early_checkout)

        attendance.delete()
        with patch("hrms.views.timezone.now") as mocked_now:
            mocked_now.return_value = at_local_time(17, 0)
            self.client.post(reverse("clock_action", args=["check-in"]))
            mocked_now.return_value = at_local_time(17, 59)
            check_out = self.client.post(reverse("clock_action", args=["check-out"]))
            self.assertTrue(check_out.json()["success"])
        self.assertTrue(Attendance.objects.get(employee=self.employee, date=today).is_early_checkout)

    def test_unlinked_account_cannot_clock_as_first_active_employee(self):
        unlinked_user = get_user_model().objects.create_user(
            username="unlinked",
            password="UnlinkedUserPassword!456",
        )
        self.client.force_login(unlinked_user)
        response = self.client.post(reverse("clock_action", args=["check-in"]))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Attendance.objects.filter(employee=self.employee).count(), 0)
        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, 'data-clock-action="check-in"')
        self.assertContains(dashboard, "An administrator must link this login")

    def test_working_minutes_deduct_recorded_session_break(self):
        today = timezone.localdate()
        at_local_time = lambda hour: timezone.make_aware(
            datetime.combine(today, time(hour, 0))
        )
        attendance = Attendance.objects.create(
            employee=self.employee,
            date=today,
            check_in_at=at_local_time(9),
            check_out_at=at_local_time(18),
        )
        AttendanceSession.objects.create(
            attendance=attendance,
            check_in_at=at_local_time(9),
            check_out_at=at_local_time(18),
            break_start_at=at_local_time(13),
            break_end_at=at_local_time(14),
            break_minutes=60,
        )
        self.assertEqual(attendance.working_minutes, 480)
