from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import IncomeMonth
from app.schemas import IncomeOut, IncomeUpdate, IncomeYearCreate
from app.services.installments import money

router = APIRouter(prefix="/income", tags=["income"])


def income_out(m: IncomeMonth) -> IncomeOut:
    gross = m.base_salary + m.bonus
    pension = money(m.base_salary * m.pension_rate)
    net = gross - pension - m.health_deduction + m.gratification + m.other_income
    return IncomeOut(
        id=m.id, month=m.month, base_salary=m.base_salary, bonus=m.bonus,
        pension_rate=m.pension_rate, health_deduction=m.health_deduction,
        gratification=m.gratification, cts=m.cts, other_income=m.other_income,
        gross=gross, pension=pension, net=net,
    )


def year_rows(db: Session, user_id: int, year: int) -> list[IncomeMonth]:
    return db.scalars(
        select(IncomeMonth)
        .where(
            IncomeMonth.user_id == user_id,
            IncomeMonth.month >= date(year, 1, 1),
            IncomeMonth.month <= date(year, 12, 1),
        )
        .order_by(IncomeMonth.month)
    ).all()


@router.post("/year", response_model=list[IncomeOut], status_code=201)
def create_year(
    data: IncomeYearCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """Crea los 12 meses con los mismos valores. Estimaciones por defecto:
    gratificación (jul y dic) = un sueldo; CTS (may y nov) = (sueldo + sueldo/6) / 2.
    Son aproximaciones: edítalas con tu boleta."""
    existing = {m.month for m in year_rows(db, user_id, data.year)}
    new_rows = []
    for number in range(1, 13):
        month = date(data.year, number, 1)
        if month in existing:
            continue
        new_rows.append(
            IncomeMonth(
                user_id=user_id,
                month=month,
                base_salary=data.base_salary,
                bonus=data.bonus,
                pension_rate=data.pension_rate,
                health_deduction=data.health_deduction,
                gratification=data.base_salary if number in (7, 12) else Decimal("0"),
                cts=money((data.base_salary + data.base_salary / 6) / 2)
                if number in (5, 11)
                else Decimal("0"),
            )
        )
    db.add_all(new_rows)
    db.commit()
    return [income_out(m) for m in year_rows(db, user_id, data.year)]


@router.get("", response_model=list[IncomeOut])
def list_year(
    year: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    return [income_out(m) for m in year_rows(db, user_id, year)]


@router.patch("/{income_id}", response_model=IncomeOut)
def update_month(
    income_id: int,
    data: IncomeUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    month = db.scalar(
        select(IncomeMonth).where(IncomeMonth.id == income_id, IncomeMonth.user_id == user_id)
    )
    if month is None:
        raise HTTPException(status_code=404, detail="Month not found")
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to update")
    for field, value in changes.items():
        setattr(month, field, value)
    db.commit()
    db.refresh(month)
    return income_out(month)