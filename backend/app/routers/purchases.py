from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card, Installment, Purchase
from app.schemas import PurchaseCreate, PurchaseOut
from app.services.installments import build_plan

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.post("", response_model=PurchaseOut, status_code=201)
def create_purchase(
    data: PurchaseCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    card = db.scalar(select(Card).where(Card.id == data.card_id, Card.user_id == user_id))
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.status != "active":
        raise HTTPException(status_code=409, detail="Card is closed")

    if data.entry_type == "cashback" or (data.tea is None and data.installment_count == 1):
        tea = Decimal("0")
    elif data.tea is None:
        tea = card.default_tea
    else:
        tea = data.tea

    plan = build_plan(
        purchase_date=data.purchase_date,
        amount=data.amount,
        count=data.installment_count,
        tea=tea,
        cutoff_day=card.cutoff_day,
        payment_day=card.payment_day,
    )

    purchase = Purchase(
        card_id=card.id,
        purchase_date=data.purchase_date,
        category=data.category,
        description=data.description,
        amount=data.amount,
        installment_count=data.installment_count,
        tea=tea,
        entry_type=data.entry_type,
    )
    purchase.installments = [
        Installment(
            number=p.number,
            principal=p.principal,
            interest=p.interest,
            cutoff_date=p.cutoff_date,
            billing_month=p.billing_month,
            due_date=p.due_date,
        )
        for p in plan
    ]

    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    return purchase