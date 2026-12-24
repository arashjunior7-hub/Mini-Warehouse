from fastapi import Request, HTTPException, status, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User

def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="لطفاً ابتدا وارد سیستم شوید."
        )
    
    user = db.query(User).filter(User.Id == user_id).first()
    if not user or not user.IsActive:
        request.session.clear()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="حساب کاربری شما غیرفعال شده است. لطفاً دوباره وارد شوید."
        )
    
    return str(user.Id)

def require_admin(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="شما دسترسی به این بخش را ندارید."
        )
    
    user = db.query(User).filter(User.Id == user_id).first()
    if not user or not user.IsActive or user.Role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="شما دسترسی به این بخش را ندارید."
        )
    
    return True

def require_login_html(request: Request, db: Session = Depends(get_db)):
    """
    Dependency برای مسیرهای HTML: اگه کاربر لاگین نباشه یا غیرفعال باشه،
    به صفحه لاگین ریدایرکت می‌کنه.
    """
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    
    user = db.query(User).filter(User.Id == user_id).first()
    if not user or not user.IsActive:
        request.session.clear()
        return None
    
    return user