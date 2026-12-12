from django.contrib import admin
from .models import (Department, Employee, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday, AuditLog,
                     AttendanceCorrection, ExpenseClaim, Advance, Loan, LedgerEntry, Notification, AttendanceSession)
admin.site.register([Department, Employee, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday, AuditLog,
                     AttendanceCorrection, ExpenseClaim, Advance, Loan, LedgerEntry, Notification, AttendanceSession])
