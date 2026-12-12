from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.http import HttpResponse
import csv
from django.contrib.auth.views import LoginView
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.db.models import Q, Sum
from django.utils import timezone
from django.db.models import Q, Sum, Count
from django.views.decorators.http import require_POST
from decimal import Decimal
from datetime import datetime, timedelta
from calendar import monthrange
from .models import (Employee, Department, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday,
                     AuditLog, AttendanceCorrection, ExpenseClaim, Advance, Loan, LedgerEntry, Notification)
from .forms import (EmployeeForm, DepartmentForm, AttendanceForm, LeaveRequestForm, PayrollForm,
                    LeaveBalanceForm, HolidayForm, AttendanceCorrectionForm, ExpenseClaimForm,
                    AdvanceForm, LoanForm)


def audit(request, action, detail=""):
    AuditLog.objects.create(user=request.user if request.user.is_authenticated else None, action=action, detail=detail)


def current_employee(request):
    if hasattr(request.user, "employee_profile"):
        return request.user.employee_profile
    return Employee.objects.filter(status="Active").first()


def create_notification(user, title, message, link=""):
    if user:
        Notification.objects.create(user=user, title=title, message=message, link=link)

class HRMSLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True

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
    work_mode = attendance.work_mode if attendance else "In office"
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
        "working_minutes": attendance.working_minutes if attendance else 0,
        "check_in_time": timezone.localtime(attendance.check_in_at).strftime("%I:%M %p") if attendance and attendance.check_in_at else "",
        "check_out_time": timezone.localtime(attendance.check_out_at).strftime("%I:%M %p") if attendance and attendance.check_out_at else "",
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
    data = Employee.objects.select_related("department").all()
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
    form = AttendanceForm(request.POST or None)
    if form.is_valid():
        obj = form.save(commit=False)
        Attendance.objects.update_or_create(employee=obj.employee,date=obj.date,defaults={"status":obj.status,"check_in":obj.check_in,"check_out":obj.check_out,"remarks":obj.remarks})
        messages.success(request,"Attendance saved."); return redirect("attendance")
    return render(request,"hrms/attendance.html",{"form":form,"records":Attendance.objects.select_related("employee")[:100]})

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
            audit(request, "Leave request submitted", f"{leave.employee.full_name}: {leave.leave_type}")
            messages.success(request,"Leave request submitted.")
            return redirect("leaves")
    return render(request,"hrms/leaves.html",{"form":form,"leaves":LeaveRequest.objects.select_related("employee").all()})

@login_required
def leave_decision(request, pk, decision):
    if request.method == "POST" and decision in ["Approved","Rejected"]:
        obj=get_object_or_404(LeaveRequest,pk=pk); obj.status=decision; obj.save(update_fields=["status"])
        audit(request, f"Leave {decision.lower()}", f"{obj.employee.full_name}: {obj.leave_type}")
        messages.success(request,f"Leave {decision.lower()}.")
    return redirect("leaves")

@login_required
def payroll(request):
    form = PayrollForm(request.POST or None)
    if form.is_valid(): form.save(); audit(request, "Payroll record created"); messages.success(request,"Payroll record created."); return redirect("payroll")
    return render(request,"hrms/payroll.html",{"form":form,"records":Payroll.objects.select_related("employee").all()})


@login_required
def payroll_toggle_paid(request, pk):
    if request.method == "POST":
        record = get_object_or_404(Payroll, pk=pk)
        record.paid = not record.paid
        record.save(update_fields=["paid"])
        audit(request, "Payroll payment status changed", f"{record.employee.full_name}, {record.month}/{record.year}")
        messages.success(request, "Payroll payment status updated.")
    return redirect("payroll")


@login_required
def leave_balances(request):
    form = LeaveBalanceForm(request.POST or None)
    if form.is_valid():
        LeaveBalance.objects.update_or_create(
            employee=form.cleaned_data["employee"],
            year=form.cleaned_data["year"],
            defaults={key: form.cleaned_data[key] for key in ("casual", "sick", "earned", "unpaid")},
        )
        audit(request, "Leave balance updated")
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
    payroll_summary = Payroll.objects.filter(year=today.year).values("month").annotate(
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
        writer.writerow(["Employee", "Date", "Status", "Check In", "Check Out", "Remarks"])
        for record in Attendance.objects.select_related("employee").all():
            writer.writerow([record.employee.full_name, record.date, record.status,
                             record.check_in or "", record.check_out or "", record.remarks])
    elif report_type == "leaves":
        writer.writerow(["Employee", "Type", "Start", "End", "Reason", "Status"])
        for leave in LeaveRequest.objects.select_related("employee").all():
            writer.writerow([leave.employee.full_name, leave.leave_type, leave.start_date,
                             leave.end_date, leave.reason, leave.status])
    else:
        writer.writerow(["Employee", "Month", "Year", "Basic", "Allowances", "Deductions", "Net", "Paid"])
        for record in Payroll.objects.select_related("employee").all():
            writer.writerow([record.employee.full_name, record.month, record.year, record.basic,
                             record.allowances, record.deductions, record.net_salary, "Yes" if record.paid else "No"])
    return response


@login_required
@require_POST
def clock_action(request, action):
    employee = current_employee(request)
    if not employee:
        return JsonResponse({"success": False, "message": "No employee profile is linked to this account."}, status=400)
    today = timezone.localdate()
    attendance, _ = Attendance.objects.get_or_create(employee=employee, date=today)
    now = timezone.now()
    active_session = attendance.sessions.filter(check_out_at__isnull=True).first()

    if action == "check-in":
        if active_session:
            return JsonResponse({"success": False, "message": "You are already checked in."})
        work_mode = request.POST.get("work_mode", "In office")
        if work_mode not in ("In office", "Out of office", "Remote"):
            work_mode = "In office"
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
            attendance.check_in = timezone.localtime(now).time().replace(microsecond=0)
        attendance.status = "Present"
        attendance.is_late = timezone.localtime(now).time() > datetime.strptime("09:30", "%H:%M").time()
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
            return JsonResponse({"success": False, "message": "Check in before starting a break."})
        if active_session.break_start_at and not active_session.break_end_at:
            return JsonResponse({"success": False, "message": "Break is already running."})
        active_session.break_start_at = now
        active_session.break_end_at = None
        active_session.save(update_fields=["break_start_at", "break_end_at"])
        attendance.break_start_at = now
        attendance.break_end_at = None
        attendance.save(update_fields=["break_start_at", "break_end_at"])
    elif action == "break-end":
        if not active_session or not active_session.break_start_at or active_session.break_end_at:
            return JsonResponse({"success": False, "message": "No active break found."})
        minutes = max(0, int((now - active_session.break_start_at).total_seconds() // 60))
        active_session.break_minutes += minutes
        active_session.break_end_at = now
        active_session.save(update_fields=["break_minutes", "break_end_at"])
        attendance.break_minutes += minutes
        attendance.break_end_at = now
        attendance.save(update_fields=["break_minutes", "break_end_at"])
    elif action == "check-out":
        if not active_session:
            return JsonResponse({"success": False, "message": "You need to check in first."})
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
        attendance.check_out = timezone.localtime(now).time().replace(microsecond=0)
        attendance.check_out_latitude = request.POST.get("latitude") or None
        attendance.check_out_longitude = request.POST.get("longitude") or None
        attendance.check_out_location = request.POST.get("location", "").strip()[:255]
        attendance.save()
        create_notification(request.user, "Checked out", f"Check-out recorded at {timezone.localtime(now):%I:%M %p}", "/")
    else:
        return JsonResponse({"success": False, "message": "Unknown clock action."}, status=400)

    attendance.refresh_from_db()
    open_session = attendance.sessions.filter(check_out_at__isnull=True).exists()
    break_running = attendance.sessions.filter(
        check_out_at__isnull=True,
        break_start_at__isnull=False,
        break_end_at__isnull=True,
    ).exists()
    audit(request, f"Attendance {action}", f"{employee.full_name}")
    return JsonResponse({
        "success": True,
        "message": action.replace("-", " ").title(),
        "working_minutes": attendance.working_minutes,
        "break_running": break_running,
        "checked_in": open_session,
        "checked_out": not open_session,
    })


@login_required
def employee_detail(request, pk):
    employee = get_object_or_404(Employee.objects.select_related("department", "user"), pk=pk)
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
    if form.is_valid():
        correction = form.save(commit=False)
        if employee:
            correction.employee = employee
            correction.save()
            create_notification(request.user, "Correction submitted", "Your attendance correction is pending approval.", "/attendance/corrections/")
            audit(request, "Attendance correction submitted", employee.full_name)
            messages.success(request, "Attendance correction request submitted.")
            return redirect("attendance_corrections")
    queryset = AttendanceCorrection.objects.select_related("employee", "attendance")
    if not request.user.is_superuser and employee:
        queryset = queryset.filter(employee=employee)
    return render(request, "hrms/attendance_corrections.html", {"form": form, "corrections": queryset.all()})


@login_required
def correction_decision(request, pk, decision):
    if request.method == "POST" and decision in ("Approved", "Rejected"):
        correction = get_object_or_404(AttendanceCorrection, pk=pk)
        correction.status = decision
        correction.save(update_fields=["status"])
        if decision == "Approved":
            record = correction.attendance
            record.check_in_at = correction.requested_check_in
            record.check_in = timezone.localtime(correction.requested_check_in).time().replace(microsecond=0)
            if correction.requested_check_out:
                record.check_out_at = correction.requested_check_out
                record.check_out = timezone.localtime(correction.requested_check_out).time().replace(microsecond=0)
            record.save()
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
    if not request.user.is_superuser and employee:
        expenses = ExpenseClaim.objects.filter(employee=employee)
        advances = Advance.objects.filter(employee=employee)
        loans = Loan.objects.filter(employee=employee)
        ledger = LedgerEntry.objects.filter(employee=employee)
        payroll = Payroll.objects.filter(employee=employee)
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
    return render(request, "hrms/payslip.html", {"payroll": payroll})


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
