from django.db import models
from django.utils import timezone
from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator

class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    def __str__(self): return self.name

class Employee(models.Model):
    EMPLOYMENT = [("Full-time","Full-time"),("Part-time","Part-time"),("Contract","Contract"),("Intern","Intern")]
    STATUS = [("Active","Active"),("Inactive","Inactive")]
    employee_id = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    date_of_joining = models.DateField()
    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT, default="Full-time")
    status = models.CharField(max_length=10, choices=STATUS, default="Active")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    address = models.TextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    emergency_contact = models.CharField(max_length=100, blank=True)
    emergency_phone = models.CharField(max_length=20, blank=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="employee_profile")
    blood_group = models.CharField(max_length=10, blank=True)
    marital_status = models.CharField(max_length=20, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    account_number = models.CharField(max_length=30, blank=True)
    ifsc_code = models.CharField(max_length=20, blank=True)
    pan_number = models.CharField(max_length=20, blank=True)
    uan_number = models.CharField(max_length=30, blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    @property
    def full_name(self): return f"{self.first_name} {self.last_name}"
    def __str__(self): return f"{self.employee_id} - {self.full_name}"

class Attendance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.localdate)
    STATUS = [("Present","Present"),("Absent","Absent"),("Half Day","Half Day"),("Leave","Leave")]
    status = models.CharField(max_length=10, choices=STATUS, default="Present")
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)
    break_start_at = models.DateTimeField(null=True, blank=True)
    break_end_at = models.DateTimeField(null=True, blank=True)
    break_minutes = models.PositiveIntegerField(default=0)
    check_in_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_in_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_in_location = models.CharField(max_length=255, blank=True)
    check_out_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_location = models.CharField(max_length=255, blank=True)
    is_late = models.BooleanField(default=False)
    is_early_checkout = models.BooleanField(default=False)
    WORK_MODES = [("In office", "In office"), ("Out of office", "Out of office"), ("Remote", "Remote")]
    work_mode = models.CharField(max_length=20, choices=WORK_MODES, default="In office")
    @property
    def working_minutes(self):
        sessions = self.sessions.all()
        if sessions.exists():
            total = 0
            for session in sessions:
                total += session.duration_minutes
            return total
        if not self.check_in_at:
            return 0
        end = self.check_out_at or timezone.now()
        elapsed = int((end - self.check_in_at).total_seconds() // 60)
        elapsed -= self.break_minutes
        if self.break_start_at and not self.break_end_at:
            elapsed -= max(0, int((timezone.now() - self.break_start_at).total_seconds() // 60))
        return max(0, elapsed)
    class Meta:
        unique_together = ("employee", "date")
        ordering = ["-date"]


class AttendanceSession(models.Model):
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE, related_name="sessions")
    check_in_at = models.DateTimeField()
    check_out_at = models.DateTimeField(null=True, blank=True)
    break_start_at = models.DateTimeField(null=True, blank=True)
    break_end_at = models.DateTimeField(null=True, blank=True)
    break_minutes = models.PositiveIntegerField(default=0)
    work_mode = models.CharField(max_length=20, default="In office")
    check_in_location = models.CharField(max_length=255, blank=True)
    check_out_location = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["check_in_at"]

    @property
    def duration_minutes(self):
        if not self.check_out_at:
            end = timezone.now()
        else:
            end = self.check_out_at
        elapsed = max(0, int((end - self.check_in_at).total_seconds() // 60))
        break_minutes = self.break_minutes
        if self.break_start_at and not self.break_end_at:
            break_minutes += max(0, int((timezone.now() - self.break_start_at).total_seconds() // 60))
        return max(0, elapsed - break_minutes)


class ConsultancyClient(models.Model):
    CLIENT_TYPES = [
        ("Individual", "Individual"),
        ("Builder", "Builder"),
        ("Financial Institution", "Financial institution"),
        ("Government", "Government body"),
        ("Company", "Company"),
        ("Other", "Other"),
    ]
    name = models.CharField(max_length=180)
    client_type = models.CharField(max_length=24, choices=CLIENT_TYPES, default="Individual")
    contact_person = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class ConsultancyService(models.Model):
    name = models.CharField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    default_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class ConsultancyCase(models.Model):
    ASSET_TYPES = [
        ("Residential", "Residential property"),
        ("Commercial", "Commercial property"),
        ("Industrial", "Industrial property"),
        ("Agricultural", "Agricultural property"),
        ("Machinery", "Machinery / equipment"),
        ("Building project", "Building / project"),
        ("Other", "Other"),
    ]
    STATUSES = [
        ("New", "New"),
        ("Site visit", "Site visit"),
        ("In progress", "In progress"),
        ("Awaiting documents", "Awaiting documents"),
        ("Draft report", "Draft report"),
        ("Submitted", "Submitted"),
        ("Completed", "Completed"),
        ("On hold", "On hold"),
        ("Cancelled", "Cancelled"),
    ]
    PRIORITIES = [("Normal", "Normal"), ("Urgent", "Urgent")]
    PAYMENT_STATUSES = [
        ("Not invoiced", "Not invoiced"),
        ("Pending", "Pending"),
        ("Part paid", "Part paid"),
        ("Paid", "Paid"),
    ]
    title = models.CharField(max_length=180)
    asset_type = models.CharField(max_length=24, choices=ASSET_TYPES, default="Residential")
    property_address = models.TextField(blank=True)
    district = models.CharField(max_length=100, blank=True)
    received_on = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, choices=STATUSES, default="New")
    priority = models.CharField(max_length=10, choices=PRIORITIES, default="Normal")
    quoted_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    payment_status = models.CharField(max_length=16, choices=PAYMENT_STATUSES, default="Not invoiced")
    report_reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    assigned_to = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="consultancy_cases"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="consultancy_cases_created",
    )
    client = models.ForeignKey(ConsultancyClient, on_delete=models.PROTECT, related_name="cases")
    service = models.ForeignKey(ConsultancyService, on_delete=models.PROTECT, related_name="cases")

    class Meta:
        ordering = ["-created_at"]


class ConsultancyDocument(models.Model):
    name = models.CharField(max_length=160)
    file = models.FileField(
        upload_to="consultancy/case_documents/",
        validators=[FileExtensionValidator(allowed_extensions=["pdf", "png", "jpg", "jpeg", "doc", "docx", "xls", "xlsx"])],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    case = models.ForeignKey(ConsultancyCase, on_delete=models.CASCADE, related_name="documents")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="consultancy_documents_uploaded",
    )

    class Meta:
        ordering = ["-uploaded_at"]

class LeaveRequest(models.Model):
    TYPES = [("Casual","Casual"),("Sick","Sick"),("Earned","Earned"),("Unpaid","Unpaid")]
    STATES = [("Pending","Pending"),("Approved","Approved"),("Rejected","Rejected")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    leave_type = models.CharField(max_length=20, choices=TYPES)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATES, default="Pending")
    applied_at = models.DateTimeField(auto_now_add=True)

class Payroll(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    basic = models.DecimalField(max_digits=12, decimal_places=2)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    @property
    def net_salary(self): return self.basic + self.allowances - self.deductions
    class Meta:
        unique_together = ("employee", "month", "year")
        ordering = ["-year", "-month"]


class LeaveBalance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    year = models.PositiveSmallIntegerField(default=timezone.localdate().year)
    casual = models.PositiveSmallIntegerField(default=12)
    sick = models.PositiveSmallIntegerField(default=10)
    earned = models.PositiveSmallIntegerField(default=15)
    unpaid = models.PositiveSmallIntegerField(default=0)

    class Meta:
        unique_together = ("employee", "year")


class Holiday(models.Model):
    name = models.CharField(max_length=120)
    date = models.DateField(unique=True)
    is_optional = models.BooleanField(default=False)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.name} ({self.date})"


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=180)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AttendanceCorrection(models.Model):
    STATES = [("Pending", "Pending"), ("Approved", "Approved"), ("Rejected", "Rejected")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendance_corrections")
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE, related_name="corrections")
    requested_check_in = models.DateTimeField()
    requested_check_out = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATES, default="Pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ExpenseClaim(models.Model):
    STATES = [("Pending", "Pending"), ("Approved", "Approved"), ("Rejected", "Rejected"), ("Paid", "Paid")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="expense_claims")
    category = models.CharField(max_length=100)
    description = models.TextField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    expense_date = models.DateField(default=timezone.localdate)
    receipt = models.FileField(upload_to="expense_receipts/", blank=True)
    status = models.CharField(max_length=10, choices=STATES, default="Pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]


class Advance(models.Model):
    STATES = [("Pending", "Pending"), ("Approved", "Approved"), ("Rejected", "Rejected"), ("Settled", "Settled")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="advances")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATES, default="Pending")
    requested_on = models.DateField(default=timezone.localdate)


class Loan(models.Model):
    STATES = [("Active", "Active"), ("Closed", "Closed"), ("Pending", "Pending"), ("Rejected", "Rejected")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="loans")
    principal = models.DecimalField(max_digits=12, decimal_places=2)
    monthly_deduction = models.DecimalField(max_digits=12, decimal_places=2)
    remaining = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATES, default="Pending")
    start_date = models.DateField(default=timezone.localdate)
    reason = models.CharField(max_length=255)


class LedgerEntry(models.Model):
    TYPES = [("Credit", "Credit"), ("Debit", "Debit")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="ledger_entries")
    entry_type = models.CharField(max_length=6, choices=TYPES)
    category = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.TextField(blank=True)
    entry_date = models.DateField(default=timezone.localdate)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-entry_date", "-created_at"]


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hrms_notifications")
    title = models.CharField(max_length=180)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
