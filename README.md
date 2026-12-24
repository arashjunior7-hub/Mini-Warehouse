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
- SQL Server Express
- ODBC Driver 17 for SQL Server
- Docker (اختیاری، برای اجرای آسان‌تر)

## نحوه نصب و اجرا

### روش اول: اجرا با Docker (پیشنهادی)

اگر Docker Desktop را نصب دارید، مراحل زیر را دنبال کنید:

۱. فایل `.env.example` را کپی کرده و نام آن را به `.env` تغییر دهید:
```bash
cp .env.example .env


## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
