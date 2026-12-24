from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Product, Transaction
from app.auth_utils import get_current_user
from pydantic import BaseModel, Field
from uuid import UUID

router = APIRouter(prefix="/inventory", tags=["Inventory"])

class InventoryAction(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)
    note: str = ""
    created_by: UUID

@router.post("/in")
def stock_in(action: InventoryAction, db: Session = Depends(get_db), user_id: str = Depends(get_current_user)):
    product = db.query(Product).filter(
        Product.Id == action.product_id, Product.IsDeleted == False
    ).with_hint(Product, "WITH (UPDLOCK, HOLDLOCK)").first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    
    product.Quantity += action.quantity
    new_transaction = Transaction(
        ProductId=action.product_id, Type="IN", Quantity=action.quantity,
        Note=action.note, CreatedBy=action.created_by
    )
    db.add(new_transaction)
    db.commit()
    return {"message": "کالا با موفقیت وارد انبار شد", "new_quantity": product.Quantity}

@router.post("/out")
def stock_out(action: InventoryAction, db: Session = Depends(get_db), user_id: str = Depends(get_current_user)):
    product = db.query(Product).filter(
        Product.Id == action.product_id, Product.IsDeleted == False
    ).with_hint(Product, "WITH (UPDLOCK, HOLDLOCK)").first()
    if not product:
        raise HTTPException(status_code=404, detail="محصول پیدا نشد")
    if product.Quantity < action.quantity:
        raise HTTPException(status_code=400, detail="موجودی کافی نیست")
    
    product.Quantity -= action.quantity
    new_transaction = Transaction(
        ProductId=action.product_id, Type="OUT", Quantity=action.quantity,
        Note=action.note, CreatedBy=action.created_by
    )
    db.add(new_transaction)
    db.commit()
    return {"message": "کالا با موفقیت از انبار خارج شد", "new_quantity": product.Quantity}