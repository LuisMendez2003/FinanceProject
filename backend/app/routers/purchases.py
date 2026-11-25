from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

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

@router.get("", response_model=list[PurchaseOut])
def list_purchases(
    card_id: int | None = None,
    include_deleted: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    stmt = (
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Card.user_id == user_id)
        .options(selectinload(Purchase.installments))
        .order_by(Purchase.purchase_date.desc(), Purchase.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if card_id is not None:
        stmt = stmt.where(Purchase.card_id == card_id)
    if not include_deleted:
        stmt = stmt.where(Purchase.deleted_at.is_(None))
    return db.scalars(stmt).all()


@router.get("/{purchase_id}", response_model=PurchaseOut)
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = db.scalar(
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Purchase.id == purchase_id, Card.user_id == user_id)
        .options(selectinload(Purchase.installments))
    )
    if purchase is None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    return purchase