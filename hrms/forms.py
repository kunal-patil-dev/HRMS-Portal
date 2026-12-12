from django import forms
from .models import Employee, Department, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday, AttendanceCorrection, ExpenseClaim, Advance, Loan

class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

class EmployeeForm(StyledModelForm):
    class Meta:
        model = Employee
        fields = ["employee_id","first_name","last_name","email","phone","department","designation",
                  "date_of_joining","employment_type","status","basic_salary","address",
                  "date_of_birth","emergency_contact","emergency_phone","blood_group","marital_status",
                  "bank_name","account_number","ifsc_code","pan_number","uan_number","user"]
        widgets = {"date_of_joining": forms.DateInput(attrs={"type":"date"}),
                   "date_of_birth": forms.DateInput(attrs={"type":"date"}),
                   "address": forms.Textarea(attrs={"rows":3})}

class DepartmentForm(StyledModelForm):
    class Meta: model = Department; fields = ["name","description"]

class AttendanceForm(StyledModelForm):
    class Meta:
        model = Attendance
        fields = ["employee","date","status","check_in","check_out","remarks"]
        widgets = {"date": forms.DateInput(attrs={"type":"date"}), "check_in": forms.TimeInput(attrs={"type":"time"}), "check_out": forms.TimeInput(attrs={"type":"time"})}

class LeaveRequestForm(StyledModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["employee","leave_type","start_date","end_date","reason"]
        widgets = {"start_date": forms.DateInput(attrs={"type":"date"}), "end_date": forms.DateInput(attrs={"type":"date"}), "reason": forms.Textarea(attrs={"rows":3})}
    def clean(self):
        data = super().clean()
        if data.get("start_date") and data.get("end_date") and data["end_date"] < data["start_date"]:
            self.add_error("end_date", "End date cannot be before start date.")
        return data

class PayrollForm(StyledModelForm):
    class Meta:
        model = Payroll
        fields = ["employee","month","year","basic","allowances","deductions","paid"]


class LeaveBalanceForm(StyledModelForm):
    class Meta:
        model = LeaveBalance
        fields = ["employee", "year", "casual", "sick", "earned", "unpaid"]


class HolidayForm(StyledModelForm):
    class Meta:
        model = Holiday
        fields = ["name", "date", "is_optional"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}


class AttendanceCorrectionForm(StyledModelForm):
    class Meta:
        model = AttendanceCorrection
        fields = ["attendance", "requested_check_in", "requested_check_out", "reason"]
        widgets = {
            "requested_check_in": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "requested_check_out": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }


class ExpenseClaimForm(StyledModelForm):
    class Meta:
        model = ExpenseClaim
        fields = ["employee", "category", "description", "amount", "expense_date", "receipt"]
        widgets = {
            "expense_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class AdvanceForm(StyledModelForm):
    class Meta:
        model = Advance
        fields = ["employee", "amount", "reason", "requested_on"]
        widgets = {"requested_on": forms.DateInput(attrs={"type": "date"}), "reason": forms.Textarea(attrs={"rows": 3})}


class LoanForm(StyledModelForm):
    class Meta:
        model = Loan
        fields = ["employee", "principal", "monthly_deduction", "remaining", "start_date", "reason"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"})}
