import os
from fastapi import FastAPI, Request, Form, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.database import engine, Base, get_db
from app.routes import auth, products, inventory, reports
from app.models import User, Product, Transaction, Category
from app.auth_utils import require_admin
from passlib.context import CryptContext
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError
import uuid
import io
import csv
from datetime import datetime, timedelta
from dotenv import load_dotenv
from sqlalchemy import or_, and_
from fastapi_csrf_protect import CsrfProtect
from fastapi_csrf_protect.exceptions import CsrfProtectError
from pydantic_settings import BaseSettings

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

load_dotenv()

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Mini Warehouse System", version="2.0.0")

secret_key = os.getenv("SECRET_KEY")
if not secret_key:
    raise ValueError("SECRET_KEY environment variable is not set! Please check your .env file.")

# --- تنظیمات Templates (قبل از CSRF handler) ---
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# --- CSRF Configuration ---
class CsrfSettings(BaseSettings):
    secret_key: str = secret_key
    cookie_samesite: str = "lax"
    cookie_secure: bool = False

@CsrfProtect.load_config
def get_csrf_config():
    return CsrfSettings()

csrf = CsrfProtect()

@app.exception_handler(CsrfProtectError)
async def csrf_protect_exception_handler(request: Request, exc: CsrfProtectError):
    return templates.TemplateResponse(
        request=request, name="error.html",
        context={"status_code": 403, "error_title": "خطای امنیتی", "error_message": "درخواست شما نامعتبر است (CSRF). لطفاً صفحه را رفرش کنید و دوباره تلاش کنید."},
        status_code=403
    )

app.add_middleware(SessionMiddleware, secret_key=secret_key)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(inventory.router)
app.include_router(reports.router)

def jalali_to_gregorian(jalali_str):
    try:
        parts = jalali_str.split('-')
        if len(parts) != 3:
            return None
        jy, jm, jd = int(parts[0]), int(parts[1]), int(parts[2])
        jy += 1595
        days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
        if jm < 7:
            days += (jm - 1) * 31
        else:
            days += ((jm - 7) * 30) + 186
        gy = 400 * (days // 146097)
        days %= 146097
        if days > 36524:
            days -= 1
            gy += 100 * (days // 36524)
            days %= 36524
            if days >= 365:
                days += 1
        gy += 4 * (days // 1461)
        days %= 1461
        if days > 365:
            gy += (days - 1) // 365
            days = (days - 1) % 365
        gd = days + 1
        sal_a = [0, 31, 29 if (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        gm = 0
        while gm < 13 and gd > sal_a[gm]:
            gd -= sal_a[gm]
            gm += 1
        return datetime(gy, gm, gd)
    except (ValueError, TypeError, IndexError):
        return None

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="login.html", context={"csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    await csrf.validate_csrf(request)
    user = db.query(User).filter(User.Username == username).first()
    
    if not user or not pwd_context.verify(password, user.PasswordHash):
        csrf_token, signed_token = csrf.generate_csrf_tokens()
        response = templates.TemplateResponse(request=request, name="login.html", context={"error": "نام کاربری یا رمز عبور اشتباه است!", "csrf_token": csrf_token})
        csrf.set_csrf_cookie(signed_token, response)
        return response
    
    if not user.IsActive:
        csrf_token, signed_token = csrf.generate_csrf_tokens()
        response = templates.TemplateResponse(request=request, name="login.html", context={"error": "حساب کاربری شما غیرفعال شده است. با مدیر سیستم تماس بگیرید.", "csrf_token": csrf_token})
        csrf.set_csrf_cookie(signed_token, response)
        return response
    
    request.session["user_id"] = str(user.Id)
    request.session["username"] = user.Username
    request.session["role"] = user.Role
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, page: int = 1, search: str = "", db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    low_stock_count = db.query(Product).filter(Product.Quantity < Product.MinStock, Product.IsDeleted == False).count()
    
    per_page = 5
    query = db.query(Product).options(joinedload(Product.category)).filter(Product.IsDeleted == False)
    
    if search:
        query = query.filter(
            or_(
                Product.Name.contains(search),
                Product.Sku.contains(search),
                Product.Location.contains(search)
            )
        )
    
    total_products = query.count()
    total_pages = (total_products + per_page - 1) // per_page
    if total_pages == 0:
        total_pages = 1
    
    products = query.order_by(Product.CreatedAt.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    all_products = db.query(Product).filter(Product.IsDeleted == False).all()
    chart_labels = [p.Name for p in all_products]
    chart_data = [p.Quantity for p in all_products]
    
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(
        request=request, 
        name="dashboard.html", 
        context={
            "username": request.session.get("username"), 
            "products": products,
            "page": page,
            "total_pages": total_pages,
            "search": search,
            "role": request.session.get("role"),
            "low_stock_count": low_stock_count,
            "chart_labels": chart_labels,
            "chart_data": chart_data,
            "csrf_token": csrf_token
        }
    )
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.get("/categories", response_class=HTMLResponse)
async def categories_page(request: Request, db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    categories = db.query(Category).all()
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="categories.html", context={"categories": categories, "csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/categories", response_class=HTMLResponse)
async def add_category_submit(request: Request, name: str = Form(...), description: str = Form(None), db: Session = Depends(get_db)):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    new_category = Category(Name=name, Description=description)
    try:
        db.add(new_category)
        db.commit()
    except IntegrityError:
        db.rollback()
        categories = db.query(Category).all()
        return templates.TemplateResponse(
            request=request, name="categories.html", 
            context={"categories": categories, "error": "این دسته‌بندی قبلاً ثبت شده است."}
        )
    return RedirectResponse(url="/categories", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/users", response_class=HTMLResponse)
async def users_page(request: Request, db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    users = db.query(User).all()
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="users.html", context={"users": users, "current_user_id": request.session.get("user_id"), "csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.get("/add-user", response_class=HTMLResponse)
async def add_user_page(request: Request, admin: bool = Depends(require_admin)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="add_user.html", context={"csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/add-user", response_class=HTMLResponse)
async def add_user_submit(
    request: Request, username: str = Form(...), password: str = Form(...), 
    role: str = Form(...), db: Session = Depends(get_db), admin: bool = Depends(require_admin)
):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    if role not in ["admin", "staff"]:
        return templates.TemplateResponse(
            request=request, name="add_user.html", 
            context={"error": "نقش انتخاب شده نامعتبر است. فقط admin یا staff مجاز است."}
        )
    
    hashed_password = pwd_context.hash(password)
    new_user = User(Username=username, PasswordHash=hashed_password, Role=role, IsActive=True)
    
    try:
        db.add(new_user)
        db.commit()
    except IntegrityError:
        db.rollback()
        return templates.TemplateResponse(
            request=request, name="add_user.html", 
            context={"error": "این نام کاربری قبلاً ثبت شده است."}
        )
    
    return RedirectResponse(url="/users", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/toggle-user-status/{user_id}")
async def toggle_user_status(request: Request, user_id: str, db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user = db.query(User).filter(User.Id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="کاربر پیدا نشد")
    
    if str(user.Id) == request.session.get("user_id"):
        raise HTTPException(status_code=400, detail="شما نمی‌توانید وضعیت حساب خودتان را تغییر دهید.")
    
    user.IsActive = not user.IsActive
    db.commit()
    return RedirectResponse(url="/users", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/delete-user/{user_id}")
async def delete_user(request: Request, user_id: str, db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user = db.query(User).filter(User.Id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="کاربر پیدا نشد")
    
    if str(user.Id) == request.session.get("user_id"):
        raise HTTPException(status_code=400, detail="شما نمی‌توانید حساب کاربری خودتان را حذف کنید.")
    
    try:
        db.delete(user)
        db.commit()
    except IntegrityError:
        db.rollback()
        user.IsActive = False
        db.commit()
        return RedirectResponse(url="/users", status_code=status.HTTP_303_SEE_OTHER)
    
    return RedirectResponse(url="/users", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/add-product", response_class=HTMLResponse)
async def add_product_page(request: Request, db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    categories = db.query(Category).all()
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="add_product.html", context={"categories": categories, "csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/add-product", response_class=HTMLResponse)
async def add_product_submit(
    request: Request, name: str = Form(...), sku: str = Form(None), category_id: str = Form(None), 
    unit: str = Form(...), quantity: int = Form(..., ge=0), min_stock: int = Form(..., ge=0), 
    location: str = Form(None), db: Session = Depends(get_db)
):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    if not sku or sku.strip() == "":
        sku = f"AUTO-{str(uuid.uuid4())[:8].upper()}"
    
    new_product = Product(
        Name=name, Sku=sku, CategoryId=category_id if category_id else None, 
        Unit=unit, Quantity=quantity, MinStock=min_stock, Location=location
    )
    
    try:
        db.add(new_product)
        db.commit()
    except IntegrityError:
        db.rollback()
        categories = db.query(Category).all()
        return templates.TemplateResponse(
            request=request, name="add_product.html", 
            context={"error": "کد کالا (SKU) وارد شده تکراری است. لطفاً کد دیگری وارد کنید.", "categories": categories}
        )
    
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/edit-product/{product_id}", response_class=HTMLResponse)
async def edit_product_page(request: Request, product_id: str, db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    product = db.query(Product).filter(Product.Id == product_id, Product.IsDeleted == False).first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    
    categories = db.query(Category).all()
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="edit_product.html", context={"product": product, "categories": categories, "csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/edit-product/{product_id}", response_class=HTMLResponse)
async def edit_product_submit(
    request: Request, product_id: str, name: str = Form(...), sku: str = Form(None), 
    category_id: str = Form(None), unit: str = Form(...), min_stock: int = Form(..., ge=0), 
    location: str = Form(None), db: Session = Depends(get_db)
):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    product = db.query(Product).filter(Product.Id == product_id, Product.IsDeleted == False).first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    
    product.Name = name
    if not sku or sku.strip() == "":
        sku = f"AUTO-{str(uuid.uuid4())[:8].upper()}"
    product.Sku = sku
    product.CategoryId = category_id if category_id else None
    product.Unit = unit
    product.MinStock = min_stock
    product.Location = location
    
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        categories = db.query(Category).all()
        return templates.TemplateResponse(
            request=request, name="edit_product.html", 
            context={"product": product, "categories": categories, "error": "کد کالا (SKU) وارد شده تکراری است."}
        )
    
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.post("/delete-product/{product_id}")
async def delete_product_submit(request: Request, product_id: str, db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    product = db.query(Product).filter(Product.Id == product_id, Product.IsDeleted == False).first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    
    if product.Quantity > 0:
        raise HTTPException(status_code=400, detail="حذف محصول فقط در صورت موجودی صفر مجاز است")
    
    product.IsDeleted = True
    db.commit()
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/inventory-action/{product_id}/{action_type}", response_class=HTMLResponse)
async def inventory_action_page(request: Request, product_id: str, action_type: str, db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    if action_type not in ["IN", "OUT"]:
        raise HTTPException(status_code=400, detail="نوع عملیات نامعتبر است.")
    
    product = db.query(Product).filter(Product.Id == product_id, Product.IsDeleted == False).first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    title = "ورود کالا" if action_type == "IN" else "خروج کالا"
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="inventory_action.html", context={"product": product, "action_type": action_type, "title": title, "csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/inventory-action/{product_id}/{action_type}", response_class=HTMLResponse)
async def inventory_action_submit(
    request: Request, product_id: str, action_type: str, 
    quantity: int = Form(..., gt=0), note: str = Form(None), db: Session = Depends(get_db)
):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    if action_type not in ["IN", "OUT"]:
        raise HTTPException(status_code=400, detail="نوع عملیات نامعتبر است.")
    
    product = db.query(Product).filter(Product.Id == product_id, Product.IsDeleted == False).with_for_update().first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")

    if action_type == "IN":
        product.Quantity += quantity
    else:
        if product.Quantity < quantity:
            db.rollback()
            raise HTTPException(status_code=400, detail="موجودی کافی نیست")
        product.Quantity -= quantity

    new_transaction = Transaction(ProductId=product_id, Type=action_type, Quantity=quantity, Note=note, CreatedBy=request.session["user_id"])
    db.add(new_transaction)
    db.commit()
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/reports-page", response_class=HTMLResponse)
async def reports_page(request: Request, start_date: str = "", end_date: str = "", db: Session = Depends(get_db)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    low_stock = db.query(Product).filter(Product.Quantity < Product.MinStock, Product.IsDeleted == False).all()
    
    transactions_query = db.query(Transaction)
    if start_date:
        start = jalali_to_gregorian(start_date)
        if start:
            transactions_query = transactions_query.filter(Transaction.CreatedAt >= start)
    if end_date:
        end = jalali_to_gregorian(end_date)
        if end:
            end = end + timedelta(days=1)
            transactions_query = transactions_query.filter(Transaction.CreatedAt < end)
    
    transactions = transactions_query.order_by(Transaction.CreatedAt.desc()).limit(50).all()
    
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(
        request=request, name="reports.html", 
        context={"low_stock_products": low_stock, "transactions": transactions, "start_date": start_date, "end_date": end_date, "csrf_token": csrf_token}
    )
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.get("/export-low-stock")
async def export_low_stock(db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    low_stock = db.query(Product).filter(Product.Quantity < Product.MinStock, Product.IsDeleted == False).all()
    output = io.StringIO()
    output.write('\ufeff')
    writer = csv.writer(output)
    writer.writerow(["نام محصول", "کد کالا", "موجودی فعلی", "حداقل موجودی", "واحد"])
    for p in low_stock:
        writer.writerow([p.Name, p.Sku, p.Quantity, p.MinStock, p.Unit])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=low_stock_report.csv"})

@app.get("/export-transactions")
async def export_transactions(db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    transactions = db.query(Transaction).order_by(Transaction.CreatedAt.desc()).all()
    output = io.StringIO()
    output.write('\ufeff')
    writer = csv.writer(output)
    writer.writerow(["تاریخ", "نوع تراکنش", "مقدار", "توضیحات"])
    for t in transactions:
        writer.writerow([t.CreatedAt.strftime('%Y-%m-%d %H:%M'), t.Type, t.Quantity, t.Note or ''])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=transactions_report.csv"})

@app.get("/export-low-stock-pdf")
async def export_low_stock_pdf(db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    low_stock = db.query(Product).filter(Product.Quantity < Product.MinStock, Product.IsDeleted == False).all()
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(name='TitleStyle', parent=styles['Heading1'], alignment=1)
    elements.append(Paragraph("Low Stock Report", title_style))
    elements.append(Spacer(1, 20))
    
    data = [['Name', 'SKU', 'Quantity', 'Min Stock']]
    for p in low_stock:
        data.append([p.Name, p.Sku or '-', str(p.Quantity), str(p.MinStock)])
    
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(table)
    
    doc.build(elements)
    buffer.seek(0)
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=low_stock_report.pdf"})

@app.get("/export-transactions-pdf")
async def export_transactions_pdf(db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    transactions = db.query(Transaction).order_by(Transaction.CreatedAt.desc()).all()
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(name='TitleStyle', parent=styles['Heading1'], alignment=1)
    elements.append(Paragraph("Transactions Report", title_style))
    elements.append(Spacer(1, 20))
    
    data = [['Date', 'Type', 'Quantity', 'Note']]
    for t in transactions:
        data.append([t.CreatedAt.strftime('%Y-%m-%d %H:%M'), t.Type, str(t.Quantity), t.Note or '-'])
    
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(table)
    
    doc.build(elements)
    buffer.seek(0)
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=transactions_report.pdf"})

@app.get("/danger-zone", response_class=HTMLResponse)
async def danger_zone_page(request: Request, admin: bool = Depends(require_admin)):
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="danger_zone.html", context={"csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/danger-zone/confirm", response_class=HTMLResponse)
async def danger_zone_confirm(
    request: Request, password: str = Form(...), db: Session = Depends(get_db), admin: bool = Depends(require_admin)
):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user = db.query(User).filter(User.Id == request.session.get("user_id")).first()
    if not user or not pwd_context.verify(password, user.PasswordHash):
        csrf_token, signed_token = csrf.generate_csrf_tokens()
        response = templates.TemplateResponse(
            request=request, name="danger_zone.html", 
            context={"error": "رمز عبور ادمین اشتباه است!", "csrf_token": csrf_token}
        )
        csrf.set_csrf_cookie(signed_token, response)
        return response
    
    csrf_token, signed_token = csrf.generate_csrf_tokens()
    response = templates.TemplateResponse(request=request, name="danger_zone_confirm.html", context={"csrf_token": csrf_token})
    csrf.set_csrf_cookie(signed_token, response)
    return response

@app.post("/danger-zone/execute")
async def danger_zone_execute(request: Request, db: Session = Depends(get_db), admin: bool = Depends(require_admin)):
    await csrf.validate_csrf(request)
    if "user_id" not in request.session:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    products = db.query(Product).filter(Product.IsDeleted == False).all()
    for p in products:
        p.IsDeleted = True
    db.commit()
    
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

@app.exception_handler(status.HTTP_404_NOT_FOUND)
async def not_found_exception_handler(request: Request, exc: HTTPException):
    return templates.TemplateResponse(
        request=request, name="error.html", 
        context={"status_code": 404, "error_title": "صفحه پیدا نشد", "error_message": "آدرسی که وارد کرده‌اید وجود ندارد یا حذف شده است."},
        status_code=404
    )

@app.exception_handler(status.HTTP_403_FORBIDDEN)
async def forbidden_exception_handler(request: Request, exc: HTTPException):
    return templates.TemplateResponse(
        request=request, name="error.html", 
        context={"status_code": 403, "error_title": "دسترسی غیرمجاز", "error_message": "شما اجازه دسترسی به این بخش را ندارید."},
        status_code=403
    )