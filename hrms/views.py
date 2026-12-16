from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count, Sum
import csv
from django.contrib.auth.views import LoginView
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.text import slugify
from django.db.models import Q, Sum, Count
from django.views.decorators.http import require_POST
from decimal import Decimal
from datetime import datetime, timedelta
from io import BytesIO
from calendar import monthrange
from django.conf import settings
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .models import (Employee, Department, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday,
                     AttendanceSession, AuditLog, AttendanceCorrection, ExpenseClaim, Advance, Loan, LedgerEntry,
                     Notification)
from .forms import (EmployeeForm, EmployeeLoginCreationForm, DepartmentForm, AttendanceForm, LeaveRequestForm, PayrollForm,
                    AttendanceRecordEditForm, LeaveBalanceForm, HolidayForm, AttendanceCorrectionForm, ExpenseClaimForm,
                    AdvanceForm, LoanForm)


def audit(request, action, detail="", employee=None, link=""):
    entry = AuditLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        action=action,
        detail=detail,
    )
    if employee and employee.email:
        subject = f"HRMS activity: {action}"
        body = (
            f"Hello {employee.full_name},\n\n"
            "An HRMS activity was recorded for your employee profile.\n\n"
            f"Activity: {action}\n"
            f"Details: {detail or action}\n"
            f"Recorded: {timezone.localtime(entry.created_at):%d %b %Y, %I:%M %p}\n"
        )
        if link:
            body += f"\nView details: {link}\n"
        recipient = employee.email
        transaction.on_commit(
            lambda: send_mail(
                subject,
                body,
                settings.DEFAULT_FROM_EMAIL,
                [recipient],
                fail_silently=False,
            )
        )
    return entry


def current_employee(request):
    return Employee.objects.filter(user=request.user, status="Active").first()


def create_notification(user, title, message, link=""):
    if user:
        Notification.objects.create(user=user, title=title, message=message, link=link)


def format_work_duration(minutes):
    hours, remainder = divmod(max(0, minutes), 60)
    return f"{hours:02d}:{remainder:02d} hrs"


def synchronize_attendance_punches(attendance, check_in_at, check_out_at):
    if check_in_at and check_out_at and check_out_at < check_in_at:
        check_out_at += timedelta(days=1)

    attendance.check_in_at = check_in_at
    attendance.check_out_at = check_out_at
    attendance.check_in = timezone.localtime(check_in_at).time().replace(microsecond=0) if check_in_at else None
    attendance.check_out = timezone.localtime(check_out_at).time().replace(microsecond=0) if check_out_at else None
    attendance.is_late = bool(
        check_in_at and timezone.localtime(check_in_at).time() > settings.ATTENDANCE_LATE_AFTER
    )
    attendance.is_early_checkout = bool(
        check_out_at and timezone.localtime(check_out_at).time() < settings.ATTENDANCE_SHIFT_END
    )

    sessions = list(attendance.sessions.order_by("check_in_at"))
    if not check_in_at:
        attendance.sessions.all().delete()
        attendance.break_start_at = None
        attendance.break_end_at = None
        attendance.break_minutes = 0
        attendance.check_in_location = ""
        attendance.check_out_location = ""
        return

    if not sessions:
        AttendanceSession.objects.create(
            attendance=attendance,
            check_in_at=check_in_at,
            check_out_at=check_out_at,
            break_start_at=attendance.break_start_at,
            break_end_at=attendance.break_end_at,
            break_minutes=attendance.break_minutes,
            work_mode=attendance.work_mode,
            check_in_location=attendance.check_in_location,
            check_out_location=attendance.check_out_location,
        )
        return

    first_session = sessions[0]
    first_session.check_in_at = check_in_at
    if len(sessions) == 1:
        first_session.check_out_at = check_out_at
        first_session.save(update_fields=["check_in_at", "check_out_at"])
    else:
        first_session.save(update_fields=["check_in_at"])
        last_session = sessions[-1]
        last_session.check_out_at = check_out_at
        last_session.save(update_fields=["check_out_at"])


class HRMSAuthenticationForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if username and password:
            user_model = get_user_model()
            username_matches = user_model._default_manager.filter(username__iexact=username)
            if username_matches.count() == 1:
                self.cleaned_data["username"] = username_matches.get().get_username()
            else:
                email_matches = user_model._default_manager.filter(email__iexact=username)
                if email_matches.count() == 1:
                    self.cleaned_data["username"] = email_matches.get().get_username()
        return super().clean()


class HRMSLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True
    authentication_form = HRMSAuthenticationForm

@login_required
def dashboard(request):
    today = timezone.localdate()
    employee = current_employee(request)
    today_attendance = Attendance.objects.filter(employee=employee, date=today).first() if employee else None
    attendance_sessions = today_attendance.sessions.order_by("check_in_at") if today_attendance else []
    month_start = today.replace(day=1)
    month_attendance = Attendance.objects.filter(employee=employee, date__gte=month_start, date__lte=today) if employee else Attendance.objects.none()
    present_days = month_attendance.filter(status="Present").count()
    late_days = month_attendance.filter(is_late=True).count()
    leave_days = LeaveRequest.objects.filter(employee=employee, status="Approved", start_date__lte=today, end_date__gte=month_start).count() if employee else 0
    total_minutes = sum(record.working_minutes for record in month_attendance)
    notifications = Notification.objects.filter(user=request.user, is_read=False)[:8]
    active_clock = today_attendance.sessions.filter(check_out_at__isnull=True).exists() if today_attendance else False
    active_break = today_attendance.sessions.filter(
        check_out_at__isnull=True,
        break_start_at__isnull=False,
        break_end_at__isnull=True,
    ).exists() if today_attendance else False
    today_working_minutes = today_attendance.working_minutes if today_attendance else 0
    team_attendance_rows = []
    team_attendance_count = 0
    if request.user.is_staff:
        team_attendance_count = Attendance.objects.filter(date=today).count()
        team_attendance_rows = Attendance.objects.filter(date=today).select_related(
            "employee"
        ).prefetch_related("sessions").order_by(
            "employee__first_name", "employee__last_name"
        )[:10]
    chart_rows = []
    for offset in range(6, -1, -1):
        chart_date = today - timedelta(days=offset)
        present = Attendance.objects.filter(date=chart_date, status="Present").count()
        chart_rows.append({
            "label": chart_date.strftime("%a"),
            "value": present,
            "date": chart_date.strftime("%d %b"),
        })
    chart_max = max([row["value"] for row in chart_rows] or [1])
    for row in chart_rows:
        row["height"] = max(8, int((row["value"] / chart_max) * 100)) if chart_max else 8
    context = {
        "employee_count": Employee.objects.filter(status="Active").count(),
        "department_count": Department.objects.count(),
        "present_count": Attendance.objects.filter(date=today, status="Present").count(),
        "pending_leaves": LeaveRequest.objects.filter(status="Pending").count(),
        "recent_employees": Employee.objects.select_related("department").order_by("-created_at")[:6],
        "recent_leaves": LeaveRequest.objects.select_related("employee").order_by("-applied_at")[:6],
        "today": today,
        "attendance_count": Attendance.objects.filter(date=today).count(),
        "approved_leaves": LeaveRequest.objects.filter(status="Approved").count(),
        "holiday_count": Holiday.objects.filter(date=today).count(),
        "monthly_payroll": Payroll.objects.filter(month=today.month, year=today.year).aggregate(total=Sum("basic"))["total"] or 0,
        "employee": employee,
        "today_attendance": today_attendance,
        "shift_start": settings.ATTENDANCE_SHIFT_START,
        "late_after": settings.ATTENDANCE_LATE_AFTER,
        "shift_end": settings.ATTENDANCE_SHIFT_END,
        "break_target_minutes": settings.ATTENDANCE_BREAK_TARGET_MINUTES,
        "daily_target_minutes": settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "today_working_minutes": today_working_minutes,
        "today_working_label": format_work_duration(today_working_minutes),
        "daily_target_label": format_work_duration(settings.ATTENDANCE_DAILY_TARGET_MINUTES),
        "daily_target_reached": today_working_minutes >= settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "attendance_sessions": attendance_sessions,
        "active_clock": active_clock,
        "active_break": active_break,
        "present_days": present_days,
        "late_days": late_days,
        "leave_days": leave_days,
        "total_working_hours": round(total_minutes / 60, 1),
        "attendance_history": month_attendance.order_by("-date")[:12],
        "notifications": notifications,
        "notification_count": notifications.count(),
        "month_name": today.strftime("%B %Y"),
        "chart_rows": chart_rows,
        "office_present": Attendance.objects.filter(date=today, work_mode="In office", status="Present").count(),
        "outside_present": Attendance.objects.filter(date=today, work_mode="Out of office", status="Present").count(),
        "team_attendance_rows": team_attendance_rows,
        "team_attendance_count": team_attendance_count,
    }
    return render(request, "hrms/dashboard.html", context)


@login_required
def dashboard_live_data(request):
    """Return dashboard KPIs calculated from current MySQL records."""
    today = timezone.localdate()
    employee = current_employee(request)
    attendance = Attendance.objects.filter(employee=employee, date=today).first() if employee else None
    current_break = bool(attendance and attendance.break_start_at and not attendance.break_end_at)
    checked_in = bool(attendance and attendance.sessions.filter(check_out_at__isnull=True).exists())
    work_mode = attendance.work_mode if attendance else "Not checked in"
    break_running = bool(attendance and attendance.sessions.filter(
        check_out_at__isnull=True,
        break_start_at__isnull=False,
        break_end_at__isnull=True,
    ).exists())
    return JsonResponse({
        "employee_count": Employee.objects.filter(status="Active").count(),
        "department_count": Department.objects.count(),
        "present_count": Attendance.objects.filter(date=today, status="Present").count(),
        "pending_leaves": LeaveRequest.objects.filter(status="Pending").count(),
        "checked_in": checked_in,
        "on_break": current_break,
        "has_employee": employee is not None,
        "working_minutes": attendance.working_minutes if attendance else 0,
        "daily_target_minutes": settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "daily_target_label": format_work_duration(settings.ATTENDANCE_DAILY_TARGET_MINUTES),
        "daily_target_reached": bool(
            attendance and attendance.working_minutes >= settings.ATTENDANCE_DAILY_TARGET_MINUTES
        ),
        "is_late": bool(attendance and attendance.is_late),
        "is_early_checkout": bool(attendance and attendance.is_early_checkout),
        "check_in_time": timezone.localtime(attendance.check_in_at).strftime("%I:%M %p") if attendance and attendance.check_in_at else "",
        "check_out_time": timezone.localtime(attendance.check_out_at).strftime("%I:%M %p") if attendance and attendance.check_out_at else "",
        "check_in_location": attendance.check_in_location if attendance else "",
        "check_out_location": attendance.check_out_location if attendance else "",
        "notification_count": Notification.objects.filter(user=request.user, is_read=False).count(),
        "work_mode": work_mode,
        "active_clock": checked_in,
        "break_running": break_running,
        "office_present": Attendance.objects.filter(date=today, work_mode="In office", status="Present").count(),
        "outside_present": Attendance.objects.filter(date=today, work_mode="Out of office", status="Present").count(),
        "updated_at": timezone.localtime().strftime("%d %b %Y, %I:%M:%S %p"),
    })

@login_required
def employees(request):
    q = request.GET.get("q", "")
    data = Employee.objects.select_related("department", "user").all()
    if q: data = data.filter(Q(first_name__icontains=q)|Q(last_name__icontains=q)|Q(employee_id__icontains=q)|Q(email__icontains=q))
    return render(request, "hrms/employees.html", {"employees":data, "q":q})

@login_required
def employee_add(request):
    form = EmployeeForm(request.POST or None)
    if form.is_valid():
        form.save(); messages.success(request, "Employee added successfully."); return redirect("employees")
    return render(request, "hrms/form.html", {"form":form,"title":"Add Employee","back_url":reverse("employees")})

@login_required
def employee_edit(request, pk):
    obj = get_object_or_404(Employee, pk=pk); form = EmployeeForm(request.POST or None, instance=obj)
    if form.is_valid():
        form.save(); messages.success(request, "Employee updated."); return redirect("employees")
    return render(request, "hrms/form.html", {"form":form,"title":"Edit Employee","back_url":reverse("employees")})

@login_required
def employee_delete(request, pk):
    if request.method == "POST":
        get_object_or_404(Employee,pk=pk).delete(); messages.success(request,"Employee deleted.")
    return redirect("employees")

@login_required
def departments(request):
    form = DepartmentForm(request.POST or None)
    if form.is_valid(): form.save(); messages.success(request,"Department added."); return redirect("departments")
    return render(request,"hrms/departments.html",{"departments":Department.objects.all(),"form":form})

@login_required
def attendance(request):
    can_manage_attendance = request.user.is_staff
    if request.method == "POST" and not can_manage_attendance:
        raise PermissionDenied
    form = AttendanceForm(request.POST or None) if can_manage_attendance else None
    if form and form.is_valid():
        obj = form.save(commit=False)
        check_in_at = timezone.make_aware(datetime.combine(obj.date, obj.check_in)) if obj.check_in else None
        check_out_at = timezone.make_aware(datetime.combine(obj.date, obj.check_out)) if obj.check_out else None
        with transaction.atomic():
            record, created = Attendance.objects.get_or_create(
                employee=obj.employee,
                date=obj.date,
                defaults={
                    "status": obj.status,
                    "check_in": obj.check_in,
                    "check_out": obj.check_out,
                    "remarks": obj.remarks,
                },
            )
            if not created:
                form.add_error(None, "An attendance record already exists for this employee and date. Use Edit in the record list.")
            else:
                record.work_mode = "In office"
                synchronize_attendance_punches(record, check_in_at, check_out_at)
                record.save()
                audit(
                    request,
                    "Manual attendance created",
                    f"{record.employee.full_name} on {record.date}: {record.status}",
                    employee=record.employee,
                )
                messages.success(request, "Attendance saved.")
                return redirect("attendance")
    employee = current_employee(request)
    today = timezone.localdate()
    today_attendance = Attendance.objects.filter(employee=employee, date=today).first() if employee else None
    active_clock = today_attendance.sessions.filter(check_out_at__isnull=True).exists() if today_attendance else False
    active_break = today_attendance.sessions.filter(
        check_out_at__isnull=True,
        break_start_at__isnull=False,
        break_end_at__isnull=True,
    ).exists() if today_attendance else False
    records = Attendance.objects.select_related("employee").prefetch_related(
        "sessions"
    ).order_by("-date", "employee__first_name")
    if not can_manage_attendance:
        records = records.filter(employee=employee) if employee else records.none()
    page_obj = Paginator(records, 25).get_page(request.GET.get("page"))
    return render(request, "hrms/attendance.html", {
        "form": form,
        "records": page_obj.object_list,
        "page_obj": page_obj,
        "can_manage_attendance": can_manage_attendance,
        "employee": employee,
        "today": today,
        "today_attendance": today_attendance,
        "today_working_minutes": today_attendance.working_minutes if today_attendance else 0,
        "today_working_label": format_work_duration(
            today_attendance.working_minutes if today_attendance else 0
        ),
        "active_clock": active_clock,
        "active_break": active_break,
        "attendance_sessions": today_attendance.sessions.order_by("check_in_at") if today_attendance else [],
        "shift_start": settings.ATTENDANCE_SHIFT_START,
        "late_after": settings.ATTENDANCE_LATE_AFTER,
        "shift_end": settings.ATTENDANCE_SHIFT_END,
        "break_target_minutes": settings.ATTENDANCE_BREAK_TARGET_MINUTES,
        "daily_target_minutes": settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "daily_target_label": format_work_duration(settings.ATTENDANCE_DAILY_TARGET_MINUTES),
        "daily_target_reached": bool(
            today_attendance and today_attendance.working_minutes >= settings.ATTENDANCE_DAILY_TARGET_MINUTES
        ),
    })


@login_required
def attendance_record_edit(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    record = get_object_or_404(Attendance.objects.select_related("employee"), pk=pk)
    form = AttendanceRecordEditForm(request.POST or None, instance=record)

    if request.method == "POST" and form.is_valid():
        check_in = form.cleaned_data["check_in"]
        check_out = form.cleaned_data["check_out"]
        check_in_at = timezone.make_aware(datetime.combine(record.date, check_in)) if check_in else None
        check_out_at = timezone.make_aware(datetime.combine(record.date, check_out)) if check_out else None
        if check_in_at and check_out_at and check_out_at < check_in_at:
            check_out_at += timedelta(days=1)
        sessions = list(record.sessions.order_by("check_in_at"))
        if len(sessions) > 1 and check_in_at and check_in_at > sessions[1].check_in_at:
            form.add_error("check_in", "The first check-in cannot be later than a later session's check-in.")
        if len(sessions) > 1 and check_out_at and check_out_at < sessions[-1].check_in_at:
            form.add_error("check_out", "The final check-out cannot be earlier than the last session's check-in.")

        if not form.errors:
            previous_state = (
                f"status={record.status}, check-in={record.check_in}, check-out={record.check_out}, "
                f"late={record.is_late}"
            )
            with transaction.atomic():
                record = form.save(commit=False)
                synchronize_attendance_punches(record, check_in_at, check_out_at)
                record.save()
                audit(
                    request,
                    "Attendance adjusted",
                    f"{record.employee.full_name} on {record.date}; {previous_state}; "
                    f"status={record.status}, check-in={record.check_in}, check-out={record.check_out}, "
                    f"late={record.is_late}; reason={form.cleaned_data['adjustment_note']}",
                    employee=record.employee,
                )
            messages.success(request, "Attendance record updated; late status was recalculated from check-in time.")
            return redirect("attendance")

    return render(request, "hrms/form.html", {
        "form": form,
        "title": f"Adjust attendance — {record.employee.full_name} ({record.date})",
        "back_url": reverse("attendance"),
    })


@login_required
def leaves(request):
    form = LeaveRequestForm(request.POST or None)
    if form.is_valid():
        leave = form.save(commit=False)
        overlap = LeaveRequest.objects.filter(
            employee=leave.employee,
            status__in=["Pending", "Approved"],
            start_date__lte=leave.end_date,
            end_date__gte=leave.start_date,
        ).exists()
        if overlap:
            form.add_error(None, "This employee already has a pending or approved leave for these dates.")
        else:
            leave.save()
            audit(
                request,
                "Leave request submitted",
                f"{leave.employee.full_name}: {leave.leave_type}",
                employee=leave.employee,
            )
            messages.success(request,"Leave request submitted.")
            return redirect("leaves")
    return render(request,"hrms/leaves.html",{"form":form,"leaves":LeaveRequest.objects.select_related("employee").all()})

@login_required
def leave_decision(request, pk, decision):
    if request.method == "POST" and decision in ["Approved","Rejected"]:
        obj=get_object_or_404(LeaveRequest,pk=pk); obj.status=decision; obj.save(update_fields=["status"])
        audit(
            request,
            f"Leave {decision.lower()}",
            f"{obj.employee.full_name}: {obj.leave_type}",
            employee=obj.employee,
        )
        messages.success(request,f"Leave {decision.lower()}.")
    return redirect("leaves")

@login_required
def payroll(request):
    if request.method == "POST" and not request.user.is_staff:
        raise PermissionDenied

    form = PayrollForm(request.POST or None) if request.user.is_staff else None
    if form and form.is_valid():
        record = form.save()
        payslip_url = request.build_absolute_uri(
            reverse("payslip_download", args=[record.pk])
        )
        audit(
            request,
            "Payroll record created",
            f"{record.employee.full_name}, {record.month}/{record.year}",
            employee=record.employee,
            link=payslip_url,
        )
        messages.success(request, "Payroll record created.")
        return redirect("payroll")

    records = Payroll.objects.select_related("employee")
    if not request.user.is_staff:
        employee = current_employee(request)
        records = records.filter(employee=employee) if employee else records.none()
    return render(request, "hrms/payroll.html", {"form": form, "records": records})


@login_required
@require_POST
def payroll_toggle_paid(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    record = get_object_or_404(Payroll, pk=pk)
    record.paid = not record.paid
    record.save(update_fields=["paid"])
    payslip_url = request.build_absolute_uri(reverse("payslip_download", args=[record.pk]))
    audit(
        request,
        "Payroll payment status changed",
        f"{record.employee.full_name}, {record.month}/{record.year}",
        employee=record.employee,
        link=payslip_url,
    )
    messages.success(request, "Payroll payment status updated.")
    return redirect("payroll")


@login_required
def leave_balances(request):
    form = LeaveBalanceForm(request.POST or None)
    if form.is_valid():
        balance, _ = LeaveBalance.objects.update_or_create(
            employee=form.cleaned_data["employee"],
            year=form.cleaned_data["year"],
            defaults={key: form.cleaned_data[key] for key in ("casual", "sick", "earned", "unpaid")},
        )
        audit(
            request,
            "Leave balance updated",
            f"{balance.employee.full_name}, year {balance.year}",
            employee=balance.employee,
        )
        messages.success(request, "Leave balance saved.")
        return redirect("leave_balances")
    balances = LeaveBalance.objects.select_related("employee").all()
    return render(request, "hrms/leave_balances.html", {"form": form, "balances": balances})


@login_required
def holidays(request):
    form = HolidayForm(request.POST or None)
    if form.is_valid():
        form.save()
        audit(request, "Holiday added")
        messages.success(request, "Holiday added.")
        return redirect("holidays")
    return render(request, "hrms/holidays.html", {"form": form, "holidays": Holiday.objects.all()})


@login_required
def reports(request):
    today = timezone.localdate()
    departments = Department.objects.annotate(employee_count=Count("employee")).order_by("name")
    attendance_status = Attendance.objects.filter(date=today).values("status").annotate(total=Count("id")).order_by("status")
    payroll_records = Payroll.objects.filter(year=today.year)
    if not request.user.is_staff:
        employee = current_employee(request)
        payroll_records = payroll_records.filter(employee=employee) if employee else payroll_records.none()
    payroll_summary = payroll_records.values("month").annotate(
        gross=Sum("basic"), allowances=Sum("allowances"), deductions=Sum("deductions")
    ).order_by("month")
    leave_summary = LeaveRequest.objects.values("status").annotate(total=Count("id")).order_by("status")
    audit_logs = AuditLog.objects.select_related("user").all()[:15]
    return render(request, "hrms/reports.html", {
        "departments": departments,
        "attendance_status": attendance_status,
        "payroll_summary": payroll_summary,
        "leave_summary": leave_summary,
        "audit_logs": audit_logs,
        "today": today,
    })


@login_required
def export_report(request, report_type):
    if report_type not in ("employees", "attendance", "leaves", "payroll"):
        return redirect("reports")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{report_type}.csv"'
    writer = csv.writer(response)

    if report_type == "employees":
        writer.writerow(["Employee ID", "Name", "Email", "Department", "Designation", "Status", "Joining Date"])
        for employee in Employee.objects.select_related("department"):
            writer.writerow([employee.employee_id, employee.full_name, employee.email,
                             employee.department.name if employee.department else "",
                             employee.designation, employee.status, employee.date_of_joining])
    elif report_type == "attendance":
        writer.writerow([
            "Employee", "Date", "Status", "Work Mode", "Check In", "Check Out",
            "Net Worked Minutes", "Late", "Early Checkout",
            "Check-in Location", "Check-out Location", "Remarks",
        ])
        records = Attendance.objects.select_related("employee").all()
        if not request.user.is_staff:
            employee = current_employee(request)
            records = records.filter(employee=employee) if employee else records.none()
        for record in records:
            writer.writerow([
                record.employee.full_name, record.date, record.status, record.work_mode,
                record.check_in or "", record.check_out or "", record.working_minutes,
                "Yes" if record.is_late else "No",
                "Yes" if record.is_early_checkout else "No",
                record.check_in_location, record.check_out_location, record.remarks,
            ])
    elif report_type == "leaves":
        writer.writerow(["Employee", "Type", "Start", "End", "Reason", "Status"])
        for leave in LeaveRequest.objects.select_related("employee").all():
            writer.writerow([leave.employee.full_name, leave.leave_type, leave.start_date,
                             leave.end_date, leave.reason, leave.status])
    else:
        writer.writerow(["Employee", "Month", "Year", "Basic", "Allowances", "Deductions", "Net", "Paid"])
        records = Payroll.objects.select_related("employee").all()
        if not request.user.is_staff:
            employee = current_employee(request)
            records = records.filter(employee=employee) if employee else records.none()
        for record in records:
            writer.writerow([record.employee.full_name, record.month, record.year, record.basic,
                             record.allowances, record.deductions, record.net_salary, "Yes" if record.paid else "No"])
    return response


@login_required
@require_POST
@transaction.atomic
def clock_action(request, action):
    employee = current_employee(request)
    if not employee:
        return JsonResponse({"success": False, "message": "Link this account to an active employee profile before using attendance."}, status=403)
    if action not in ("check-in", "check-out", "break-start", "break-end"):
        return JsonResponse({"success": False, "message": "Unknown clock action."}, status=400)
    work_mode = request.POST.get("work_mode", "In office")
    if action == "check-in" and work_mode not in ("In office", "Out of office", "Remote"):
        return JsonResponse({"success": False, "message": "Choose a valid work location."}, status=400)

    today = timezone.localdate()
    attendance = Attendance.objects.select_for_update().filter(employee=employee, date=today).first()
    if attendance is None:
        if action != "check-in":
            return JsonResponse({"success": False, "message": "Check in before using attendance actions."}, status=409)
        attendance, _ = Attendance.objects.get_or_create(employee=employee, date=today)
        attendance = Attendance.objects.select_for_update().get(pk=attendance.pk)

    now = timezone.now()
    local_now = timezone.localtime(now)
    active_session = attendance.sessions.select_for_update().filter(check_out_at__isnull=True).first()

    if action == "check-in":
        if active_session:
            return JsonResponse({"success": False, "message": "You are already checked in."}, status=409)
        location = request.POST.get("location", "").strip()[:255]
        from .models import AttendanceSession
        AttendanceSession.objects.create(
            attendance=attendance,
            check_in_at=now,
            work_mode=work_mode,
            check_in_location=location,
        )
        if not attendance.check_in_at:
            attendance.check_in_at = now
            attendance.check_in = local_now.time().replace(microsecond=0)
            attendance.is_late = local_now.time() > settings.ATTENDANCE_LATE_AFTER
        attendance.status = "Present"
        attendance.is_early_checkout = False
        attendance.check_in_latitude = request.POST.get("latitude") or None
        attendance.check_in_longitude = request.POST.get("longitude") or None
        attendance.check_in_location = location
        attendance.check_out_at = None
        attendance.check_out = None
        attendance.work_mode = work_mode
        attendance.save()
        create_notification(request.user, "Checked in", f"Check-in recorded at {timezone.localtime(now):%I:%M %p}", "/")
    elif action == "break-start":
        if not active_session:
            return JsonResponse({"success": False, "message": "Check in before starting a break."}, status=409)
        if active_session.break_start_at and not active_session.break_end_at:
            return JsonResponse({"success": False, "message": "Break is already running."}, status=409)
        active_session.break_start_at = now
        active_session.break_end_at = None
        active_session.save(update_fields=["break_start_at", "break_end_at"])
        attendance.break_start_at = now
        attendance.break_end_at = None
        attendance.save(update_fields=["break_start_at", "break_end_at"])
    elif action == "break-end":
        if not active_session or not active_session.break_start_at or active_session.break_end_at:
            return JsonResponse({"success": False, "message": "No active break found."}, status=409)
        minutes = max(0, int((now - active_session.break_start_at).total_seconds() // 60))
        active_session.break_minutes += minutes
        active_session.break_end_at = now
        active_session.save(update_fields=["break_minutes", "break_end_at"])
        attendance.break_minutes += minutes
        attendance.break_end_at = now
        attendance.save(update_fields=["break_minutes", "break_end_at"])
    elif action == "check-out":
        if not active_session:
            return JsonResponse({"success": False, "message": "You need to check in first."}, status=409)
        if active_session.break_start_at and not active_session.break_end_at:
            minutes = max(0, int((now - active_session.break_start_at).total_seconds() // 60))
            active_session.break_minutes += minutes
            active_session.break_end_at = now
            attendance.break_minutes += minutes
            attendance.break_end_at = now
        location = request.POST.get("location", "").strip()[:255]
        active_session.check_out_at = now
        active_session.check_out_location = location
        active_session.save()
        attendance.check_out_at = now
        attendance.check_out = local_now.time().replace(microsecond=0)
        attendance.check_out_latitude = request.POST.get("latitude") or None
        attendance.check_out_longitude = request.POST.get("longitude") or None
        attendance.check_out_location = request.POST.get("location", "").strip()[:255]
        attendance.is_early_checkout = local_now.time() < settings.ATTENDANCE_SHIFT_END
        attendance.save()
        create_notification(request.user, "Checked out", f"Check-out recorded at {timezone.localtime(now):%I:%M %p}", "/")
    attendance.refresh_from_db()
    open_session = attendance.sessions.filter(check_out_at__isnull=True).exists()
    break_running = attendance.sessions.filter(
        check_out_at__isnull=True,
        break_start_at__isnull=False,
        break_end_at__isnull=True,
    ).exists()
    audit(request, f"Attendance {action}", f"{employee.full_name}", employee=employee)
    return JsonResponse({
        "success": True,
        "message": action.replace("-", " ").title(),
        "working_minutes": attendance.working_minutes,
        "daily_target_minutes": settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "daily_target_label": format_work_duration(settings.ATTENDANCE_DAILY_TARGET_MINUTES),
        "daily_target_reached": attendance.working_minutes >= settings.ATTENDANCE_DAILY_TARGET_MINUTES,
        "is_late": attendance.is_late,
        "is_early_checkout": attendance.is_early_checkout,
        "break_running": break_running,
        "checked_in": open_session,
        "checked_out": not open_session,
    })


@login_required
def employee_detail(request, pk):
    employee = get_object_or_404(Employee.objects.select_related("department", "user"), pk=pk)
    if not request.user.is_staff and current_employee(request) != employee:
        raise Http404
    today = timezone.localdate()
    records = Attendance.objects.filter(employee=employee).order_by("-date")[:31]
    payroll = Payroll.objects.filter(employee=employee).order_by("-year", "-month")[:12]
    return render(request, "hrms/employee_detail.html", {
        "employee": employee,
        "attendance_records": records,
        "payroll_records": payroll,
        "today": today,
    })


@login_required
def employee_login_create(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    employee = get_object_or_404(Employee, pk=pk)
    if employee.is_demo or employee.user_id or employee.status != "Active":
        raise Http404

    form = EmployeeLoginCreationForm(request.POST or None, employee=employee)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            employee.user = user
            employee.save(update_fields=["user"])
            audit(request, "Employee login created", employee.full_name, employee=employee)
        messages.success(request, f"Login created for {employee.full_name}.")
        return redirect("employee_detail", pk=employee.pk)
    return render(request, "hrms/employee_login_create.html", {
        "employee": employee,
        "form": form,
    })


@login_required
def attendance_calendar(request):
    today = timezone.localdate()
    year = int(request.GET.get("year", today.year))
    month = int(request.GET.get("month", today.month))
    employee = current_employee(request)
    days_in_month = monthrange(year, month)[1]
    records = {r.date.day: r for r in Attendance.objects.filter(employee=employee, date__year=year, date__month=month)} if employee else {}
    days = [None] * datetime(year, month, 1).weekday() + [{"day": day, "record": records.get(day)} for day in range(1, days_in_month + 1)]
    return render(request, "hrms/attendance_calendar.html", {"employee": employee, "days": days, "year": year, "month": month, "month_name": datetime(year, month, 1).strftime("%B %Y")})


@login_required
def attendance_corrections(request):
    employee = current_employee(request)
    form = AttendanceCorrectionForm(request.POST or None)
    if not request.user.is_staff:
        if not employee:
            form.fields["attendance"].queryset = Attendance.objects.none()
        else:
            form.fields["attendance"].queryset = Attendance.objects.filter(employee=employee)
    if form.is_valid():
        correction = form.save(commit=False)
        if request.user.is_staff and correction.attendance_id:
            correction.employee = correction.attendance.employee
            correction.save()
            create_notification(
                correction.employee.user,
                "Attendance correction submitted",
                "An attendance correction was submitted for your review.",
                "/attendance/corrections/",
            )
            audit(
                request,
                "Attendance correction submitted",
                correction.employee.full_name,
                employee=correction.employee,
            )
            messages.success(request, "Attendance correction request submitted.")
            return redirect("attendance_corrections")
        if employee:
            correction.employee = employee
            correction.save()
            create_notification(request.user, "Correction submitted", "Your attendance correction is pending approval.", "/attendance/corrections/")
            audit(request, "Attendance correction submitted", employee.full_name, employee=employee)
            messages.success(request, "Attendance correction request submitted.")
            return redirect("attendance_corrections")
    queryset = AttendanceCorrection.objects.select_related("employee", "attendance")
    if not request.user.is_staff:
        queryset = queryset.filter(employee=employee) if employee else queryset.none()
    return render(request, "hrms/attendance_corrections.html", {"form": form, "corrections": queryset.all()})


@login_required
def correction_decision(request, pk, decision):
    if not request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST" and decision in ("Approved", "Rejected"):
        with transaction.atomic():
            correction = get_object_or_404(AttendanceCorrection, pk=pk)
            correction.status = decision
            correction.save(update_fields=["status"])
            detail = f"{correction.employee.full_name} on {correction.attendance.date}: {correction.reason}"
            if decision == "Approved":
                record = correction.attendance
                previous_state = f"status={record.status}, check-in={record.check_in}, check-out={record.check_out}"
                synchronize_attendance_punches(
                    record,
                    correction.requested_check_in,
                    correction.requested_check_out or record.check_out_at,
                )
                record.status = "Present"
                record.save()
                detail = (
                    f"{record.employee.full_name} on {record.date}; {previous_state}; "
                    f"check-in={record.check_in}, check-out={record.check_out}; reason={correction.reason}"
                )
            audit(
                request,
                f"Attendance correction {decision.lower()}",
                detail,
                employee=correction.employee,
            )
            if correction.employee.user:
                create_notification(correction.employee.user, f"Correction {decision.lower()}", f"Your attendance correction was {decision.lower()}.", "/attendance/corrections/")
            messages.success(request, f"Correction {decision.lower()}.")
    return redirect("attendance_corrections")


@login_required
def finance(request):
    employee = current_employee(request)
    expense_form = ExpenseClaimForm(request.POST or None, prefix="expense")
    advance_form = AdvanceForm(request.POST or None, prefix="advance")
    loan_form = LoanForm(request.POST or None, prefix="loan")
    if request.method == "POST" and "expense-category" in request.POST:
        expense_form = ExpenseClaimForm(request.POST, request.FILES, prefix="expense")
        if expense_form.is_valid():
            claim = expense_form.save(commit=False)
            if employee:
                claim.employee = employee
                claim.save()
                create_notification(request.user, "Expense submitted", f"Expense claim of ₹{claim.amount} submitted.", "/finance/")
                audit(
                    request,
                    "Expense claim submitted",
                    f"{claim.employee.full_name}: {claim.category}, INR {claim.amount}",
                    employee=claim.employee,
                )
                messages.success(request, "Expense claim submitted.")
                return redirect("finance")
    if request.method == "POST" and "advance-employee" in request.POST:
        advance_form = AdvanceForm(request.POST, prefix="advance")
        if advance_form.is_valid():
            advance_form.save()
            messages.success(request, "Advance request submitted.")
            return redirect("finance")
    if request.method == "POST" and "loan-employee" in request.POST:
        loan_form = LoanForm(request.POST, prefix="loan")
        if loan_form.is_valid():
            loan_form.save()
            messages.success(request, "Loan record created.")
            return redirect("finance")
    if not request.user.is_staff and employee:
        expenses = ExpenseClaim.objects.filter(employee=employee)
        advances = Advance.objects.filter(employee=employee)
        loans = Loan.objects.filter(employee=employee)
        ledger = LedgerEntry.objects.filter(employee=employee)
        payroll = Payroll.objects.filter(employee=employee)
    elif not request.user.is_staff:
        expenses = ExpenseClaim.objects.none()
        advances = Advance.objects.none()
        loans = Loan.objects.none()
        ledger = LedgerEntry.objects.none()
        payroll = Payroll.objects.none()
    else:
        expenses = ExpenseClaim.objects.select_related("employee").all()
        advances = Advance.objects.select_related("employee").all()
        loans = Loan.objects.select_related("employee").all()
        ledger = LedgerEntry.objects.select_related("employee").all()
        payroll = Payroll.objects.select_related("employee").all()
    net_salary = sum((record.net_salary for record in payroll), Decimal("0"))
    return render(request, "hrms/finance.html", {
        "employee": employee,
        "expense_form": expense_form,
        "advance_form": advance_form,
        "loan_form": loan_form,
        "expenses": expenses,
        "advances": advances,
        "loans": loans,
        "ledger": ledger,
        "payroll": payroll,
        "expense_total": expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0"),
        "net_salary": net_salary,
    })


@login_required
def payslip(request, pk):
    payroll = get_object_or_404(Payroll.objects.select_related("employee"), pk=pk)
    if not request.user.is_staff:
        employee = current_employee(request)
        if not employee or payroll.employee_id != employee.pk:
            raise Http404
    return render(request, "hrms/payslip.html", {"payroll": payroll})


def build_payslip_pdf(payroll):
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        title=f"Payslip {payroll.month}/{payroll.year}",
        author="HRMS",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PayslipTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=colors.HexColor("#087f95"),
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )
    subtitle_style = ParagraphStyle(
        "PayslipSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#4f6173"),
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )
    body_style = ParagraphStyle(
        "PayslipBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
    )
    label_style = ParagraphStyle(
        "PayslipLabel",
        parent=body_style,
        textColor=colors.HexColor("#4f6173"),
    )

    employee = payroll.employee
    department = employee.department.name if employee.department else "General"
    period = datetime(payroll.year, payroll.month, 1).strftime("%B %Y")
    employee_data = [
        [
            Paragraph("<b>Employee</b>", label_style),
            Paragraph(escape(employee.full_name), body_style),
            Paragraph("<b>Employee ID</b>", label_style),
            Paragraph(escape(employee.employee_id), body_style),
        ],
        [
            Paragraph("<b>Department</b>", label_style),
            Paragraph(escape(department), body_style),
            Paragraph("<b>Period</b>", label_style),
            Paragraph(period, body_style),
        ],
        [
            Paragraph("<b>Bank</b>", label_style),
            Paragraph(escape(employee.bank_name or "Not configured"), body_style),
            Paragraph("<b>Account</b>", label_style),
            Paragraph(escape(employee.account_number or "Not configured"), body_style),
        ],
    ]
    employee_table = Table(employee_data, colWidths=[28 * mm, 52 * mm, 28 * mm, 62 * mm])
    employee_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f2f7fa")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#d5e0e8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5e0e8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))

    amount = lambda value: f"INR {value:,.2f}"
    salary_data = [
        ["Salary component", "Amount"],
        ["Basic salary", amount(payroll.basic)],
        ["Allowances", amount(payroll.allowances)],
        ["Deductions", amount(payroll.deductions)],
        ["Net salary", amount(payroll.net_salary)],
    ]
    salary_table = Table(salary_data, colWidths=[125 * mm, 45 * mm])
    salary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0c3040")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#eaf5f8")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#07586a")),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d5e0e8")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))

    story = [
        Paragraph("HRMS PAYSLIP", title_style),
        Paragraph(f"Salary statement · {period} · {payroll.paid and 'Paid' or 'Pending'}", subtitle_style),
        employee_table,
        Spacer(1, 9 * mm),
        salary_table,
    ]
    document.build(story)
    return buffer.getvalue()


@login_required
def payslip_download(request, pk):
    payroll = get_object_or_404(Payroll.objects.select_related("employee__department"), pk=pk)
    if not request.user.is_staff:
        employee = current_employee(request)
        if not employee or payroll.employee_id != employee.pk:
            raise Http404

    employee_id = slugify(payroll.employee.employee_id) or str(payroll.employee_id)
    filename = f"payslip-{employee_id}-{payroll.year}-{payroll.month:02d}.pdf"
    response = HttpResponse(build_payslip_pdf(payroll), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def notifications(request):
    items = Notification.objects.filter(user=request.user)
    return render(request, "hrms/notifications.html", {"notifications": items})


@login_required
@require_POST
def notification_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    notification.is_read = True
    notification.save(update_fields=["is_read"])
    return redirect(notification.link or "notifications")
