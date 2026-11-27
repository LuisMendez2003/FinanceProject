from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import FixedExpense, FixedExpenseRecord
from app.schemas import (
    FixedExpenseCreate,
    FixedExpenseOut,
    FixedExpenseUpdate,
    FixedSummary,
    FixedSummaryItem,
    RecordUpsert,
)

router = APIRouter(prefix="/fixed-expenses", tags=["fixed-expenses"])


def get_owned(db: Session, expense_id: int, user_id: int) -> FixedExpense:
    expense = db.scalar(
        select(FixedExpense).where(FixedExpense.id == expense_id, FixedExpense.user_id == user_id)
    )
    if expense is None:
        raise HTTPException(status_code=404, detail="Fixed expense not found")
    return expense


@router.post("", response_model=FixedExpenseOut, status_code=201)
def create_expense(
    data: FixedExpenseCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    expense = FixedExpense(user_id=user_id, **data.model_dump())
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@router.get("", response_model=list[FixedExpenseOut])
def list_expenses(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    stmt = select(FixedExpense).where(FixedExpense.user_id == user_id)
    if not include_inactive:
        stmt = stmt.where(FixedExpense.active.is_(True))
    return db.scalars(stmt.order_by(FixedExpense.kind, FixedExpense.name)).all()


@router.get("/summary", response_model=FixedSummary)
def summary(
    month: date | None = None,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    month = (month or date.today()).replace(day=1)
    expenses = db.scalars(
        select(FixedExpense)
        .where(FixedExpense.user_id == user_id, FixedExpense.active.is_(True))
        .order_by(FixedExpense.kind, FixedExpense.name)
    ).all()
    records = {
        r.fixed_expense_id: r.amount
        for r in db.scalars(
            select(FixedExpenseRecord).where(
                FixedExpenseRecord.fixed_expense_id.in_([e.id for e in expenses]),
                FixedExpenseRecord.month == month,
            )
        )
    }
    items = [
        FixedSummaryItem(
            id=e.id,
            name=e.name,
            kind=e.kind,
            estimated_amount=e.estimated_amount,
            actual_amount=records.get(e.id),
            amount=records.get(e.id, e.estimated_amount),
        )
        for e in expenses
    ]
    zero = Decimal("0")
    services = sum((i.amount for i in items if i.kind == "service"), zero)
    subscriptions = sum((i.amount for i in items if i.kind == "subscription"), zero)
    return FixedSummary(
        month=month,
        items=items,
        total_services=services,
        total_subscriptions=subscriptions,
        total=services + subscriptions,
    )


@router.patch("/{expense_id}", response_model=FixedExpenseOut)
def update_expense(
    expense_id: int,
    data: FixedExpenseUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    expense = get_owned(db, expense_id, user_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to update")
    for field, value in changes.items():
        setattr(expense, field, value)
    db.commit()
    db.refresh(expense)
    return expense


@router.delete("/{expense_id}", status_code=204)
def deactivate_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    get_owned(db, expense_id, user_id).active = False
    db.commit()


@router.put("/{expense_id}/records", response_model=FixedSummaryItem)
def upsert_record(
    expense_id: int,
    data: RecordUpsert,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """Registra lo que realmente pagaste ese mes (luz, agua, gas...)."""
    expense = get_owned(db, expense_id, user_id)
    month = data.month.replace(day=1)
    record = db.scalar(
        select(FixedExpenseRecord).where(
            FixedExpenseRecord.fixed_expense_id == expense.id,
            FixedExpenseRecord.month == month,
        )
    )
    if record is None:
        record = FixedExpenseRecord(fixed_expense_id=expense.id, month=month, amount=data.amount)
        db.add(record)
    else:
        record.amount = data.amount
    db.commit()
    return FixedSummaryItem(
        id=expense.id,
        name=expense.name,
        kind=expense.kind,
        estimated_amount=expense.estimated_amount,
        actual_amount=data.amount,
        amount=data.amount,
    )