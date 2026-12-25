# Mini Warehouse System (سامانه انبار کوچک)

یک سیستم تحت وب برای مدیریت موجودی انبار، ساخته شده با FastAPI، SQL Server و Jinja2.

## ویژگی‌ها
- سیستم احراز هویت (ورود با رمز هش شده)
- مدیریت محصولات (افزودن، ویرایش، حذف)
- مدیریت دسته‌بندی‌ها
- مدیریت کاربران (افزودن، فعال/غیرفعال، حذف)
- ثبت ورود و خروج کالا (با جلوگیری از منفی شدن موجودی)
- گزارش‌گیری از محصولات کم‌موجود و تاریخچه تراکنش‌ها
- خروجی CSV و PDF از گزارش‌ها
- صفحه‌بندی و جستجو در لیست محصولات
- هشدار کم‌موجودی در داشبورد
- صفحات خطای سفارشی (404 و 403)
- حالت تاریک (Dark Mode)
- نمودار موجودی (Chart.js)
- اسکن بارکد (Barcode Scanning)
- تقویم شمسی (Jalali Date Picker)
- Danger Zone (حذف کامل محصولات با تایید دو مرحله‌ای)
- رابط کاربری ساده و راست‌چین (HTML/CSS)

## پیش‌نیازها
- Python 3.10+
- SQL Server Express (یا SQL Server کامل)
- ODBC Driver 17 for SQL Server
- SQL Server Management Studio (SSMS) یا `sqlcmd` (برای اجرای اسکریپت دیتابیس)
- Docker Desktop (اختیاری، برای روش اجرای آسان‌تر)

## نحوه نصب و اجرا

### روش اول: اجرا با Docker (پیشنهادی)

اگر Docker Desktop را نصب دارید، مراحل زیر را دنبال کنید:

۱. فایل `.env.example` را کپی کرده و نام آن را به `.env` تغییر دهید:
```bash
cp .env.example .env
```
در ویندوز (PowerShell):
```powershell
Copy-Item .env.example .env
```

۲. فایل `.env` را باز کرده و مقادیر زیر را تنظیم کنید:
```env
MSSQL_SA_PASSWORD=YourStrong@Passw0rd
SECRET_KEY=<یک_رشته_تصادفی_بلند>
```
> رمز `MSSQL_SA_PASSWORD` باید حداقل ۸ کاراکتر و شامل حروف بزرگ، حروف کوچک، عدد و علامت باشد. برای ساخت `SECRET_KEY` می‌توانید از دستور `python -c "import secrets; print(secrets.token_hex(32))"` استفاده کنید.

۳. کانتینرها را بسازید و اجرا کنید:
```bash
docker-compose up --build -d
```
(در نسخه‌های جدیدتر Docker از `docker compose up --build -d` استفاده کنید.)

۴. مرورگر را باز کرده و به آدرس `http://localhost:8000` بروید. اسکریپت `db/init.sql` به‌طور خودکار دیتابیس، جداول و کاربر پیش‌فرض را ایجاد می‌کند:
- نام کاربری: `admin`
- رمز عبور: `test`

برای مشاهده لاگ‌ها: `docker-compose logs -f` و برای توقف کانتینرها: `docker-compose down`.

### روش دوم: نصب دستی با Python (بدون Docker)

#### ۱. نصب پیش‌نیازها
- [Python 3.10 یا بالاتر](https://www.python.org/downloads/) (در حین نصب گزینه `Add Python to PATH` را فعال کنید)
- [SQL Server Express](https://www.microsoft.com/sql-server/sql-server-downloads) (یا SQL Server کامل) با احراز هویت Windows یا Mixed Mode
- [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
- [SQL Server Management Studio (SSMS)](https://learn.microsoft.com/sql/ssms/download-sql-server-management-studio-ssms) یا ابزار `sqlcmd` برای اجرای اسکریپت دیتابیس

بررسی نصب Python:
```bash
python --version
```
در ویندوز در صورت نیاز به جای `python` از `py -3` استفاده کنید.

#### ۲. دریافت پروژه
```bash
git clone https://github.com/arashjunior7-hub/Mini-Warehouse.git
cd Mini-Warehouse
```

#### ۳. ساخت دیتابیس
فایل `db/init.sql` را در SSMS اجرا کنید، یا با خط فرمان:
```bash
sqlcmd -S localhost\SQLEXPRESS -E -i db\init.sql
```
این اسکریپت دیتابیس `MiniWarehouse`، جداول `Users`، `Categories`، `Products` و `Transactions`، کاربر پیش‌فرض `admin` (با رمز `test`) و یک دسته‌بندی پیش‌فرض را می‌سازد.

اگر به ساختار کامل‌تر (شامل ایندکس، تریگر جلوگیری از منفی شدن موجودی و View) به همراه داده‌های نمونه نیاز دارید، به ترتیب `db/01_create_database.sql` و سپس `db/02_seed_data.sql` را اجرا کنید. این اسکریپت‌ها را با `db/init.sql` ترکیب نکنید، زیرا درج کاربر `admin` تکراری می‌شود.

#### ۴. ساخت محیط مجازی (Virtual Environment)
ویندوز (PowerShell):
```powershell
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
```
اگر اجرای اسکریپت در PowerShell مسدود شد، از `.\venv\Scripts\activate.bat` در Command Prompt استفاده کنید یا دستور زیر را اجرا نمایید:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
لینوکس / macOS:
```bash
python3 -m venv venv
source venv/bin/activate
```

#### ۵. نصب پکیج‌های Python
```bash
pip install -r requirements.txt
```

#### ۶. تنظیم فایل `.env`
فایل `.env.example` را کپی کرده و نام آن را به `.env` تغییر دهید:
```bash
cp .env.example .env
```
سپس آن را ویرایش کنید:
```env
DB_SERVER=localhost\SQLEXPRESS
DB_NAME=MiniWarehouse
SECRET_KEY=<یک_رشته_تصادفی_بلند>
PYTHONUTF8=1
```
- تنظیم `SECRET_KEY` الزامی است و بدون آن برنامه هنگام شروع خطا می‌دهد. برای ایجاد کلید تصادفی: `python -c "import secrets; print(secrets.token_hex(32))"`
- با احراز هویت Windows (Trusted Connection)، `DB_USER` و `DB_PASSWORD` را خالی بگذارید یا حذف کنید.
- با احراز هویت SQL Server، حتماً این دو مقدار را تنظیم کنید:
```env
DB_USER=sa
DB_PASSWORD=YourStrong@Passw0rd
```
- `PYTHONUTF8=1` برای نمایش درست متن فارسی در ویندوز توصیه می‌شود.

#### ۷. اجرای برنامه
**حتماً از پوشه اصلی پروژه (جایی که پوشه `app` قرار دارد) اجرا کنید**، زیرا مسیر قالب‌ها و فایل‌های استاتیک نسبت به پوشه جاری است:
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
سپس به `http://127.0.0.1:8000` (یا `http://127.0.0.1:8000/login`) بروید و با `admin` / `test` وارد شوید.

> نکته امنیتی: رمز پیش‌فرض `admin` / `test` فقط برای توسعه است؛ پیش از استفاده در محیط واقعی، رمز ادمین را تغییر دهید.

#### ۸. غیرفعال‌سازی محیط مجازی (اختیاری)
```bash
deactivate
```

## اجرای تست‌ها
```bash
pytest
```

## عیب‌یابی
- **خطای مربوط به `ODBC Driver 17` یا `Data source name not found` (pyodbc)**: درایور ODBC Driver 17 for SQL Server را نصب کنید و نام سرور در `DB_SERVER` را بررسی نمایید.
- **خطای `Login failed`**: حالت احراز هویت SQL Server را با تنظیمات `DB_USER` / `DB_PASSWORD` مطابقت دهید و مطمئن شوید سرویس SQL Server در حال اجراست.
- **خطای `SECRET_KEY environment variable is not set`**: فایل `.env` باید در پوشه اصلی پروژه قرار داشته و شامل `SECRET_KEY` باشد.
- **وجود نداشتن جدول‌ها**: اسکریپت `db/init.sql` را روی دیتابیس `MiniWarehouse` اجرا کنید.