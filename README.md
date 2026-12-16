# Company Name HRMS

## Complete project documentation
The implementation and user guide is available as [HRMS_Project_Complete_Documentation.pdf](./HRMS_Project_Complete_Documentation.pdf).
It includes installation, MySQL setup, migration, login, module usage, clock workflows, API endpoints, database structure,
backup, troubleshooting, production recommendations and actual application screenshots.

A runnable Django HRMS with a responsive dashboard. SQLite is the local default; MySQL is optional.

## Quick start (Windows)
From the project folder, run:
```powershell
.\run.bat
```
This creates/uses `.venv`, installs dependencies, checks the app, applies database migrations, and starts the site at
http://127.0.0.1:8000/. SQLite uses `db.sqlite3` by default, so MySQL does not need to be installed or running.

The existing local database has a superuser account. On a fresh database, create the first login in another
PowerShell window with:
```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```
Use the username or email address and password you created to sign in.

## Included modules
- Dashboard overview
- Employee create, list, search, edit and delete
- Department creation and directory
- Daily attendance entry and records
- Leave request entry and approve/reject actions
- Payroll entry and net salary calculation
- Django admin and login protection

## Attendance clock
- Staff can view every employee attendance record and use its **Edit** action to correct status or punch times. Late/early flags recalculate from the corrected time, and each adjustment records the staff member and reason in the audit log.
- Only one session may be open at a time: check out before checking in again. Starting additional sessions later in the day is supported; an unfinished break is closed and deducted when you check out. Invalid check-out and break actions are rejected.
- Standard shift: 9:00 AM–6:00 PM; arrivals after 9:10 AM are marked late. Punches are accepted at any time, and checkout before 6:00 PM is flagged early.
- The default daily target is 480 net minutes. The 60-minute break setting is informational; only breaks started and ended in the clock are deducted.
- Use **Out of office** for outdoor work. GPS is optional at both check-in and check-out; refusing location access never blocks a punch. GPS normally requires localhost or HTTPS.
- Each employee login must be linked to its correct active Employee profile. An unlinked admin account cannot clock against a different employee.
- A staff user can open an employee profile and choose **Create employee login**. The account is linked to that employee automatically; existing accounts can be linked from the employee edit form. Do not share one login between employees.
- Employees see their own attendance dashboard and history. Staff users see today's team attendance and can use manual attendance entry; employee clock actions always apply to the employee linked to the signed-in account.
- Create employee logins only for active employee profiles. Share initial passwords securely; users can use **Forgot password?** to set a new password.
- Change the attendance defaults in `.env` using the `ATTENDANCE_*` settings, then restart the app.

## Themes, activity emails and payslips
- Choose Cyan, Blue, Violet or Emerald from the theme selector in the signed-in app header. The selection is saved in that browser.
- Audited employee-specific actions (including attendance clock actions, leave decisions, payroll changes, and expense submissions) send an activity email to the affected employee's registered email address. Organization-wide events without a single affected employee remain in the audit log.
- Payslips are available to staff and to the employee whose profile owns the payroll record. Use **Download PDF** from Payroll or Finance; employees cannot view another employee's salary record.
- Local development uses Django's console email backend by default, so messages are written to the runserver terminal rather than sent. For actual delivery, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL` in the local `.env`. Use a mail-provider app password or secret, and never commit `.env` or credentials.

> This is a functional starter/MVP. Before production use, complete role-based permissions, backups, payroll/tax compliance rules, approval policies, and a security review. The sample leave/payroll flows are not a substitute for your company's statutory policies.

## Requirements
- Windows 10/11
- Python 3.11 or 3.12
- MySQL Server 8.x only if using MySQL instead of the default SQLite database
- PowerShell

## 1. Install and verify software
Install Python from https://www.python.org/downloads/ and tick **Add Python to PATH**.
MySQL is optional. If needed, install MySQL Community Server from https://dev.mysql.com/downloads/mysql/ . During setup, remember the MySQL root password. MySQL Workbench is optional.

Open a NEW PowerShell window:
```powershell
python --version
pip --version
mysql --version
```
If `mysql` is not recognised, add the MySQL Server `bin` folder to Windows PATH, commonly `C:\Program Files\MySQL\MySQL Server 8.0\bin`, then reopen PowerShell.

## 2. Create a database (MySQL only)
Skip this step when using the default SQLite database.
Open MySQL Workbench, connect to your local server, open a query tab and run:
```sql
CREATE DATABASE hrms
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```
Or from PowerShell:
```powershell
mysql -u root -p
```
Then type the SQL above at the `mysql>` prompt, followed by:
```sql
EXIT;
```
Important: `CREATE DATABASE` is SQL. Do not type it directly at the PowerShell `PS>` prompt.

## 3. Open the project folder
Extract the ZIP, then in PowerShell:
```powershell
cd path\to\HRMS
```

## 4. Create a virtual environment and install packages
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
If PowerShell blocks activation, run this once in that PowerShell window:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 5. Configure database connection
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
notepad .env
```
SQLite is the default. To switch to MySQL, set `DB_ENGINE=mysql` and configure the MySQL credentials. Example:
```ini
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
DB_ENGINE=mysql
DB_NAME=hrms
DB_USER=root
DB_PASSWORD=YOUR_MYSQL_PASSWORD
DB_HOST=127.0.0.1
DB_PORT=3306
```
Do not share or commit your `.env` file.

## 6. Create database tables
Run these commands from the project folder with `.venv` active:
```powershell
python manage.py check
python manage.py migrate
python manage.py createsuperuser
```
Enter username, email and password when prompted. This account can sign in to the HRMS dashboard and Django admin.

## 7. Start the project
```powershell
python manage.py runserver
```
Open http://127.0.0.1:8000/ in your browser. Sign in using the superuser username and password.
Django admin: http://127.0.0.1:8000/admin/

Stop the server with `CTRL + C`.

## Daily start-up (after initial setup)
Every time you want to run the project:
```powershell
.\run.bat
```
Then open http://127.0.0.1:8000/.

## Troubleshooting
- **Access denied for user root**: update `DB_PASSWORD`, `DB_USER` and confirm the MySQL service is running.
- **Can't connect to MySQL server**: start the MySQL80 service in Windows Services; confirm port 3306.
- **No module named django**: activate `.venv` and run `pip install -r requirements.txt`.
- **mysql is not recognised**: add the MySQL `bin` directory to PATH or use MySQL Workbench.
- **Table does not exist**: run `python manage.py migrate`.
- **Port 8000 already in use**: run `python manage.py runserver 8001` and open http://127.0.0.1:8001/.

## Database relationship overview
- Department 1 → many Employees
- Employee 1 → many Attendance records
- Employee 1 → many Leave Requests
- Employee 1 → many Payroll records

Django migrations create and maintain these tables in MySQL. Do not manually create the application tables.

## Suggested next production additions
User/HR/Manager roles and permissions, employee self-service, document uploads, shifts, holidays, leave balances, payslip PDF, salary components, statutory deductions, exports, audit history, email notifications, and automated tests.


## Live dashboard data
Dashboard KPI values are queried from the connected MySQL database and refresh every 30 seconds while the dashboard is open. Employee and leave tables use saved database records. No demo employees, fake attendance, or fake payroll records are inserted. A new database will show zero counts until staff enter real records. This is live application data, not an automatic biometric attendance or third-party HR platform sync.
