from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.queries import installment_rows
from app.schemas import InstallmentRowOut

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