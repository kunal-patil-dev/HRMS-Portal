# Company Name HRMS

## Complete project documentation
The implementation and user guide is available as [HRMS_Project_Complete_Documentation.pdf](./HRMS_Project_Complete_Documentation.pdf).
It includes installation, MySQL setup, migration, login, module usage, clock workflows, API endpoints, database structure,
backup, troubleshooting, production recommendations and actual application screenshots.

A runnable Django + MySQL HRMS starter with a responsive HTML/CSS/JavaScript dashboard.

## Included modules
- Dashboard overview
- Employee create, list, search, edit and delete
- Department creation and directory
- Daily attendance entry and records
- Leave request entry and approve/reject actions
- Payroll entry and net salary calculation
- Django admin and login protection

> This is a functional starter/MVP. Before production use, add role-based permissions, audit logs, backups, payroll/tax compliance rules, payslip generation, approval policies, and security review. The sample leave/payroll flows are not a substitute for your company's statutory policies.

## Requirements
- Windows 10/11
- Python 3.11 or 3.12
- MySQL Server 8.x and MySQL Workbench (or MySQL command line)
- PowerShell

## 1. Install and verify software
Install Python from https://www.python.org/downloads/ and tick **Add Python to PATH**.
Install MySQL Community Server from https://dev.mysql.com/downloads/mysql/ . During setup, remember the MySQL root password. MySQL Workbench is optional.

Open a NEW PowerShell window:
```powershell
python --version
pip --version
mysql --version
```
If `mysql` is not recognised, add the MySQL Server `bin` folder to Windows PATH, commonly `C:\Program Files\MySQL\MySQL Server 8.0\bin`, then reopen PowerShell.

## 2. Create the database
Open MySQL Workbench, connect to your local server, open a query tab and run:
```sql
CREATE DATABASE mauli_valuecon_hrms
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
cd path\to\Mauli_Valuecon_HRMS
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
Set `DB_PASSWORD` to the password you created for MySQL. Example:
```ini
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
DB_NAME=mauli_valuecon_hrms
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
cd path\to\Mauli_Valuecon_HRMS
.\.venv\Scripts\Activate.ps1
python manage.py runserver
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
