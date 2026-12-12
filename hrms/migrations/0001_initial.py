from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(name="Department", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=100, unique=True)), ("description", models.TextField(blank=True))]),
        migrations.CreateModel(name="Employee", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("employee_id", models.CharField(max_length=20, unique=True)), ("first_name", models.CharField(max_length=80)),
            ("last_name", models.CharField(max_length=80)), ("email", models.EmailField(max_length=254, unique=True)),
            ("phone", models.CharField(blank=True,max_length=20)), ("designation",models.CharField(blank=True,max_length=100)),
            ("date_of_joining",models.DateField()), ("employment_type",models.CharField(choices=[("Full-time","Full-time"),("Part-time","Part-time"),("Contract","Contract"),("Intern","Intern")],default="Full-time",max_length=20)),
            ("status",models.CharField(choices=[("Active","Active"),("Inactive","Inactive")],default="Active",max_length=10)),
            ("basic_salary",models.DecimalField(decimal_places=2,default=0,max_digits=12)),("address",models.TextField(blank=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("department",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,to="hrms.department"))]),
        migrations.CreateModel(name="Attendance", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("date",models.DateField(default=django.utils.timezone.localdate)),
            ("status",models.CharField(choices=[("Present","Present"),("Absent","Absent"),("Half Day","Half Day"),("Leave","Leave")],default="Present",max_length=10)),
            ("check_in",models.TimeField(blank=True,null=True)),("check_out",models.TimeField(blank=True,null=True)),
            ("remarks",models.CharField(blank=True,max_length=255)),
            ("employee",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="hrms.employee"))],
            options={"unique_together":{("employee","date")},"ordering":["-date"]}),
        migrations.CreateModel(name="LeaveRequest", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("leave_type",models.CharField(choices=[("Casual","Casual"),("Sick","Sick"),("Earned","Earned"),("Unpaid","Unpaid")],max_length=20)),
            ("start_date",models.DateField()),("end_date",models.DateField()),("reason",models.TextField()),
            ("status",models.CharField(choices=[("Pending","Pending"),("Approved","Approved"),("Rejected","Rejected")],default="Pending",max_length=10)),
            ("applied_at",models.DateTimeField(auto_now_add=True)),
            ("employee",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="hrms.employee"))]),
        migrations.CreateModel(name="Payroll", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("month",models.PositiveSmallIntegerField()),("year",models.PositiveSmallIntegerField()),
            ("basic",models.DecimalField(decimal_places=2,max_digits=12)),("allowances",models.DecimalField(decimal_places=2,default=0,max_digits=12)),
            ("deductions",models.DecimalField(decimal_places=2,default=0,max_digits=12)),("paid",models.BooleanField(default=False)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("employee",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="hrms.employee"))],
            options={"unique_together":{("employee","month","year")},"ordering":["-year","-month"]})
    ]
