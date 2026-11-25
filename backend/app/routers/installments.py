from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card, Installment, PaymentAllocation, Purchase
from app.queries import installment_rows
from app.schemas import InstallmentRowOut, InstallmentUpdate

router = APIRouter(prefix="/installments", tags=["installments"])


@router.get("", response_model=list[InstallmentRowOut])
def list_installments(
    card_id: int | None = None,
    status: Literal["pending", "partial", "paid", "open"] | None = None,
    billing_month: date | None = None,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    rows = installment_rows(user_id).subquery()
    stmt = select(rows).order_by(rows.c.due_date, rows.c.id)

    if card_id is not None:
        stmt = stmt.where(rows.c.card_id == card_id)
    if status == "open":
        stmt = stmt.where(rows.c.status != "paid")
    elif status is not None:
        stmt = stmt.where(rows.c.status == status)
    if billing_month is not None:
        stmt = stmt.where(rows.c.billing_month == billing_month)

    return [dict(r) for r in db.execute(stmt).mappings()]


@router.patch("/{installment_id}", response_model=InstallmentRowOut)
def update_installment(
    installment_id: int,
    data: InstallmentUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    found = db.execute(
        select(Installment, Purchase)
        .join(Purchase, Purchase.id == Installment.purchase_id)
        .join(Card, Card.id == Purchase.card_id)
        .where(
            Installment.id == installment_id,
            Card.user_id == user_id,
            Purchase.deleted_at.is_(None),
        )
    ).one_or_none()
    if found is None:
        raise HTTPException(status_code=404, detail="Installment not found")
    installment, purchase = found

    principal = data.principal if data.principal is not None else installment.principal
    interest = data.interest if data.interest is not None else installment.interest

    if purchase.entry_type == "purchase" and principal < 0:
        raise HTTPException(status_code=422, detail="principal cannot be negative")
    if purchase.entry_type == "cashback" and principal > 0:
        raise HTTPException(status_code=422, detail="a cashback installment must be negative")

    paid = db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount), 0)).where(
            PaymentAllocation.installment_id == installment.id
        )
    )
    if paid > 0 and principal + interest < paid:
        raise HTTPException(
            status_code=409,
            detail=f"New total is lower than the {paid} already paid on this installment.",
        )

    installment.principal = principal
    installment.interest = interest
    installment.adjusted_manually = True
    db.commit()

    rows = installment_rows(user_id).subquery()
    row = db.execute(select(rows).where(rows.c.id == installment_id)).mappings().one()
    return dict(row)