# Mini Warehouse System

A web-based inventory management system built with FastAPI, SQL Server, and Jinja2.

[Persian documentation (مستندات فارسی)](README-FA.md)

## Features
- User authentication (hashed-password login)
- Product management (add, edit, delete)
- Category management
- User management (add, activate/deactivate, delete)
- Stock-in / stock-out transactions (prevents negative inventory)
- Reports for low-stock products and transaction history
- CSV and PDF report exports
- Pagination and search in the product list
- Low-stock alerts on the dashboard
- Custom error pages (404 and 403)
- Dark mode
- Inventory chart (Chart.js)
- Barcode scanning
- Jalali (Persian) date picker
- Danger Zone (two-step confirmed deletion of all products)
- Simple, right-to-left (RTL) HTML/CSS interface

## Prerequisites
- Python 3.10+
- SQL Server Express (or full SQL Server)
- ODBC Driver 17 for SQL Server
- SQL Server Management Studio (SSMS) or `sqlcmd` (to run the database script)
- Docker Desktop (optional, for the easier setup method)

## Installation and Usage

### Method 1: Run with Docker (recommended)

If you have Docker Desktop installed, follow these steps:

1. Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
On Windows (PowerShell):
```powershell
Copy-Item .env.example .env
```

2. Open `.env` and set the following values:
```env
MSSQL_SA_PASSWORD=YourStrong@Passw0rd
SECRET_KEY=<a-long-random-secret>
```
> `MSSQL_SA_PASSWORD` must be at least 8 characters and include uppercase letters, lowercase letters, digits, and a symbol. You can generate `SECRET_KEY` with `python -c "import secrets; print(secrets.token_hex(32))"`.

3. Build and start the containers:
```bash
docker-compose up --build -d
```
(On newer Docker versions use `docker compose up --build -d`.)

4. Open `http://localhost:8000` in your browser. The `db/init.sql` script automatically creates the database, tables, and default user:
- Username: `admin`
- Password: `test`

To view logs: `docker-compose logs -f`; to stop the containers: `docker-compose down`.

### Method 2: Manual installation with Python (without Docker)

#### 1. Install prerequisites
- [Python 3.10 or newer](https://www.python.org/downloads/) (enable `Add Python to PATH` during installation)
- [SQL Server Express](https://www.microsoft.com/sql-server/sql-server-downloads) (or full SQL Server) using Windows or Mixed Mode authentication
- [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
- [SQL Server Management Studio (SSMS)](https://learn.microsoft.com/sql/ssms/download-sql-server-management-studio-ssms) or `sqlcmd` to run the database script

Verify Python is installed:
```bash
python --version
```
On Windows, use `py -3` instead of `python` if needed.

#### 2. Clone the repository
```bash
git clone https://github.com/arashjunior7-hub/Mini-Warehouse.git
cd Mini-Warehouse
```

#### 3. Create the database
Run `db/init.sql` in SSMS, or from the command line:
```bash
sqlcmd -S localhost\SQLEXPRESS -E -i db\init.sql
```
This creates the `MiniWarehouse` database, the `Users`, `Categories`, `Products`, and `Transactions` tables, the default `admin` user (password `test`), and a default category.

If you want the fuller schema (indexes, a trigger preventing negative stock, and a view) plus sample data, run `db/01_create_database.sql` and then `db/02_seed_data.sql` instead. Do not combine these scripts with `db/init.sql`, as inserting the `admin` user twice will fail.

#### 4. Create a virtual environment
Windows (PowerShell):
```powershell
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
```
If script execution is blocked in PowerShell, use `.\venv\Scripts\activate.bat` in Command Prompt, or run:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
Linux / macOS:
```bash
python3 -m venv venv
source venv/bin/activate
```

#### 5. Install Python dependencies
```bash
pip install -r requirements.txt
```

#### 6. Configure `.env`
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Then edit it:
```env
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=MiniWarehouse
SECRET_KEY=<a-long-random-secret>
PYTHONUTF8=1
```
- `SECRET_KEY` is required; the app fails to start without it. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`.
- For Windows Authentication (Trusted Connection), leave `DB_USER` and `DB_PASSWORD` empty or remove them.
- For SQL Server Authentication, set both values:
```env
DB_USER=sa
DB_PASSWORD=YourStrong@Passw0rd
```
- `PYTHONUTF8=1` is recommended on Windows for correct Persian text handling.

#### 7. Run the application
**Run from the project root** (the directory containing the `app` folder), because the template and static file paths are relative to the current working directory:
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Then visit `http://127.0.0.1:8000` (or `http://127.0.0.1:8000/login`) and sign in with `admin` / `test`.

> Security note: the default `admin` / `test` credentials are for development only; change the admin password before using the app in a real environment.

#### 8. Deactivate the virtual environment (optional)
```bash
deactivate
```

## Running Tests
```bash
pytest
```

## Troubleshooting
- **pyodbc error about `ODBC Driver 17` or `Data source name not found`**: install ODBC Driver 17 for SQL Server and check the server name in `DB_SERVER`.
- **`Login failed`**: make sure the SQL Server authentication mode matches your `DB_USER` / `DB_PASSWORD` settings and that the SQL Server service is running.
- **`SECRET_KEY environment variable is not set`**: `.env` must be in the project root and contain `SECRET_KEY`.
- **Missing tables**: run `db/init.sql` against the `MiniWarehouse` database.
