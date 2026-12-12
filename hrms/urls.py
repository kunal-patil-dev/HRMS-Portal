from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("dashboard/live-data/", views.dashboard_live_data, name="dashboard_live_data"),
    path("login/", views.HRMSLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("employees/", views.employees, name="employees"),
    path("employees/add/", views.employee_add, name="employee_add"),
    path("employees/<int:pk>/edit/", views.employee_edit, name="employee_edit"),
    path("employees/<int:pk>/delete/", views.employee_delete, name="employee_delete"),
    path("employees/<int:pk>/", views.employee_detail, name="employee_detail"),
    path("departments/", views.departments, name="departments"),
    path("attendance/", views.attendance, name="attendance"),
    path("leaves/", views.leaves, name="leaves"),
    path("leaves/<int:pk>/<str:decision>/", views.leave_decision, name="leave_decision"),
    path("payroll/", views.payroll, name="payroll"),
    path("payroll/<int:pk>/payslip/", views.payslip, name="payslip"),
    path("payroll/<int:pk>/toggle-paid/", views.payroll_toggle_paid, name="payroll_toggle_paid"),
    path("leaves/balances/", views.leave_balances, name="leave_balances"),
    path("holidays/", views.holidays, name="holidays"),
    path("reports/", views.reports, name="reports"),
    path("reports/export/<str:report_type>/", views.export_report, name="export_report"),
    path("clock/<str:action>/", views.clock_action, name="clock_action"),
    path("attendance/calendar/", views.attendance_calendar, name="attendance_calendar"),
    path("attendance/corrections/", views.attendance_corrections, name="attendance_corrections"),
    path("attendance/corrections/<int:pk>/<str:decision>/", views.correction_decision, name="correction_decision"),
    path("finance/", views.finance, name="finance"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/<int:pk>/read/", views.notification_read, name="notification_read"),
]
