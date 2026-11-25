from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card
from app.queries import installment_rows
from app.schemas import CardSummary, PendingCell, PendingMonth, PendingReport

router = APIRouter(prefix="/reports", tags=["reports"])

RECOMMENDED_USAGE = Decimal("30")
CENT = Decimal("0.01")


@router.get("/cards", response_model=list[CardSummary])
def cards_summary(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    rows = installment_rows(user_id).subquery()
    used = (
        select(rows.c.card_id, func.sum(rows.c.utilized_amount).label("used"))
        .group_by(rows.c.card_id)
        .subquery()
    )
    stmt = (
        select(Card, func.coalesce(used.c.used, Decimal("0")))
        .outerjoin(used, used.c.card_id == Card.id)
        .where(Card.user_id == user_id)
        .order_by(Card.id)
    )

    result = []
    for card, card_used in db.execute(stmt):
        usage = None
        if card.credit_limit > 0:
            usage = (card_used / card.credit_limit * 100).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
        result.append(
            CardSummary(
                id=card.id,
                name=card.name,
                status=card.status,
                credit_limit=card.credit_limit,
                used=card_used,
                available=card.credit_limit - card_used,
                usage_pct=usage,
                over_recommended=usage is not None and usage > RECOMMENDED_USAGE,
            )
        )
    return result


@router.get("/pending", response_model=PendingReport)
def pending_report(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    rows = installment_rows(user_id).subquery()
    stmt = (
        select(
            rows.c.billing_month,
            rows.c.card_id,
            rows.c.card_name,
            func.sum(rows.c.pending_amount).label("amount"),
        )
        .where(rows.c.status != "paid")
        .group_by(rows.c.billing_month, rows.c.card_id, rows.c.card_name)
        .order_by(rows.c.billing_month, rows.c.card_id)
    )

    months: dict[date, list[PendingCell]] = {}
    card_totals: dict[int, PendingCell] = {}
    for billing_month, card_id, card_name, amount in db.execute(stmt):
        months.setdefault(billing_month, []).append(
            PendingCell(card_id=card_id, card_name=card_name, amount=amount)
        )
        total_cell = card_totals.setdefault(
            card_id,
            PendingCell(card_id=card_id, card_name=card_name, amount=Decimal("0")),
        )
        total_cell.amount += amount

    return PendingReport(
        months=[
            PendingMonth(
                billing_month=month,
                cards=cells,
                total=sum((c.amount for c in cells), Decimal("0")),
            )
            for month, cells in months.items()
        ],
        card_totals=list(card_totals.values()),
        grand_total=sum((c.amount for c in card_totals.values()), Decimal("0")),
    )