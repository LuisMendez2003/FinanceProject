from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Card,
    FixedExpense,
    FixedExpenseRecord,
    IncomeMonth,
    Installment,
    Payment,
    PaymentAllocation,
    Purchase,
)
from app.services.purchase_ops import make_plan, to_installments


def dec(value, places: int = 2) -> Decimal:
    number = Decimal(str(value if value not in (None, "") else 0))
    return number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def read_sheet(wb, name: str, required: bool = True) -> list[dict]:
    if name not in wb.sheetnames:
        if required:
            raise HTTPException(422, f"Falta la hoja '{name}'. Usa un archivo exportado desde esta app.")
        return []
    rows = list(wb[name].iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(value not in (None, "") for value in row)
    ]


def import_workbook(db: Session, user_id: int, content: bytes) -> dict[str, int]:
    has_data = (
        db.scalar(select(Card.id).where(Card.user_id == user_id))
        or db.scalar(select(IncomeMonth.id).where(IncomeMonth.user_id == user_id))
        or db.scalar(select(FixedExpense.id).where(FixedExpense.user_id == user_id))
    )
    if has_data:
        raise HTTPException(409, "Esta cuenta ya tiene datos. La importación solo funciona en una cuenta vacía.")
    try:
        wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(422, "El archivo no es un Excel (.xlsx) válido")
    try:
        counts = _import(db, user_id, wb)
    except KeyError as missing:
        db.rollback()
        raise HTTPException(422, f"Falta la columna {missing} en el archivo.")
    except (ValueError, TypeError, ArithmeticError) as error:
        db.rollback()
        raise HTTPException(422, f"Dato inválido en el archivo: {error}")
    db.commit()
    return counts


def _import(db: Session, user_id: int, wb) -> dict[str, int]:
    cards: dict[str, Card] = {}
    for r in read_sheet(wb, "Tarjetas"):
        card = Card(
            user_id=user_id,
            name=str(r["Tarjeta"]),
            credit_limit=dec(r["Línea de crédito"]),
            cutoff_day=int(r["Día de corte"]),
            payment_day=int(r["Día de pago"]),
            utilization_basis="principal" if r["Utilizado cuenta"] == "Capital" else "total",
            default_tea=dec(r["TEA por defecto"], 4),
            status="active" if r["Estado"] == "Activa" else "closed",
        )
        db.add(card)
        cards[card.name] = card
    db.flush()

    rows_by_purchase: dict[int, list[dict]] = defaultdict(list)
    for r in read_sheet(wb, "Cuotas"):
        rows_by_purchase[int(r["ID compra"])].append(r)

    purchases: list[Purchase] = []
    installments_by_old_id: dict[int, Installment] = {}
    for r in read_sheet(wb, "Compras"):
        card = cards[str(r["Tarjeta"])]
        amount = dec(r["Monto"])
        count = int(r["Cuotas"])
        tea = dec(r["TEA"], 4)
        purchase_date = as_date(r["Fecha"])
        annulled = r["Anulada"] not in (None, "")
        purchase = Purchase(
            card_id=card.id,
            purchase_date=purchase_date,
            category=str(r["Categoría"]),
            description=str(r["Descripción"]),
            amount=amount,
            installment_count=count,
            tea=tea,
            entry_type="cashback" if r["Tipo"] == "Cashback" else "purchase",
            deleted_at=(
                datetime.combine(as_date(r["Anulada"]), time.min, tzinfo=timezone.utc)
                if annulled
                else None
            ),
        )
        rows = rows_by_purchase.get(int(r["ID"]), [])
        if rows and not annulled:
            # Las cuotas se copian tal cual, con sus ajustes manuales.
            purchase.installments = [
                Installment(
                    number=int(c["N° cuota"]),
                    principal=dec(c["Capital"]),
                    interest=dec(c["Interés"]),
                    cutoff_date=as_date(c["Fecha de corte"]),
                    billing_month=as_date(c["Mes de facturación"]),
                    due_date=as_date(c["Vencimiento"]),
                    adjusted_manually=c["Ajustada a mano"] == "Sí",
                )
                for c in rows
            ]
            for c, installment in zip(rows, purchase.installments):
                installments_by_old_id[int(c["ID cuota"])] = installment
        else:
            # Las compras anuladas no traen cuotas en el export: se recalculan para poder restaurarlas.
            purchase.installments = to_installments(make_plan(purchase_date, amount, count, tea, card))
        db.add(purchase)
        purchases.append(purchase)
    db.flush()

    payments: dict[int, Payment] = {}
    for r in read_sheet(wb, "Pagos", required=False):
        payment = Payment(
            card_id=cards[str(r["Tarjeta"])].id,
            amount=dec(r["Monto"]),
            paid_on=as_date(r["Fecha"]),
            note=str(r["Nota"]) if r["Nota"] else None,
        )
        db.add(payment)
        payments[int(r["ID"])] = payment
    db.flush()

    allocations = 0
    for r in read_sheet(wb, "Asignaciones", required=False):
        payment = payments.get(int(r["ID pago"]))
        installment = installments_by_old_id.get(int(r["ID cuota"]))
        if payment is None or installment is None:
            raise ValueError("una asignación apunta a un pago o cuota que no está en el archivo")
        db.add(
            PaymentAllocation(
                payment_id=payment.id, installment_id=installment.id, amount=dec(r["Monto"])
            )
        )
        allocations += 1

    income_months = 0
    for r in read_sheet(wb, "Ingresos", required=False):
        db.add(
            IncomeMonth(
                user_id=user_id,
                month=as_date(r["Mes"]),
                base_salary=dec(r["Sueldo base"]),
                bonus=dec(r["Bono"]),
                pension_rate=dec(r["Tasa AFP"], 4),
                health_deduction=dec(r["EPS"]),
                gratification=dec(r["Gratificación"]),
                cts=dec(r["CTS"]),
                other_income=dec(r["Otros ingresos"]),
            )
        )
        income_months += 1

    fixed: dict[int, FixedExpense] = {}
    for r in read_sheet(wb, "Gastos_fijos", required=False):
        expense = FixedExpense(
            user_id=user_id,
            name=str(r["Nombre"]),
            kind="service" if r["Tipo"] == "Servicio" else "subscription",
            estimated_amount=dec(r["Monto estimado"]),
            active=r["Activo"] == "Sí",
        )
        db.add(expense)
        fixed[int(r["ID"])] = expense
    db.flush()

    for r in read_sheet(wb, "Registros_fijos", required=False):
        expense = fixed.get(int(r["ID gasto"]))
        if expense is None:
            raise ValueError("un registro apunta a un gasto fijo que no está en el archivo")
        db.add(
            FixedExpenseRecord(
                fixed_expense_id=expense.id, month=as_date(r["Mes"]), amount=dec(r["Monto"])
            )
        )

    return {
        "cards": len(cards),
        "purchases": len(purchases),
        "installments": sum(len(p.installments) for p in purchases),
        "payments": len(payments),
        "allocations": allocations,
        "income_months": income_months,
        "fixed_expenses": len(fixed),
    }