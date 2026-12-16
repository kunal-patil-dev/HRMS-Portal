from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import Employee, Department, Attendance, LeaveRequest, Payroll, LeaveBalance, Holiday, AttendanceCorrection, ExpenseClaim, Advance, Loan


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class EmployeeLoginCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("username",)

    def __init__(self, *args, employee, **kwargs):
        self.employee = employee
        super().__init__(*args, **kwargs)
        self.fields["username"].initial = employee.email
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_username(self):
        username = super().clean_username()
        user_model = get_user_model()
        if user_model._default_manager.filter(username__iexact=username).exists():
            raise ValidationError("This username already exists.")
        return username

    def clean(self):
        cleaned_data = super().clean()
        user_model = get_user_model()
        if user_model._default_manager.filter(email__iexact=self.employee.email).exists():
            self.add_error(
                "username",
                "An account already uses this employee email. Link the existing account from the employee form.",
            )
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.employee.email
        if commit:
            user.save()
        return user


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

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("check_out") and not cleaned_data.get("check_in"):
            self.add_error("check_out", "Check-in time is required when a check-out time is entered.")
        if cleaned_data.get("status") in ("Absent", "Leave") and (
            cleaned_data.get("check_in") or cleaned_data.get("check_out")
        ):
            self.add_error("status", "Clear the punch times before marking attendance absent or on leave.")
        return cleaned_data


class AttendanceRecordEditForm(StyledModelForm):
    adjustment_note = forms.CharField(
        max_length=255,
        label="Adjustment reason",
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    class Meta:
        model = Attendance
        fields = ["status", "check_in", "check_out", "remarks"]
        widgets = {
            "check_in": forms.TimeInput(attrs={"type": "time"}),
            "check_out": forms.TimeInput(attrs={"type": "time"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("check_out") and not cleaned_data.get("check_in"):
            self.add_error("check_out", "Check-in time is required when a check-out time is entered.")
        if cleaned_data.get("status") in ("Absent", "Leave") and (
            cleaned_data.get("check_in") or cleaned_data.get("check_out")
        ):
            self.add_error("status", "Clear the punch times before marking attendance absent or on leave.")
        return cleaned_data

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
    month = forms.IntegerField(min_value=1, max_value=12)
    year = forms.IntegerField(min_value=1, max_value=9999)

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
