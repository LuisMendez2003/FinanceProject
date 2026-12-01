import csv
import io
from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import (
    Card, FixedExpense, FixedExpenseRecord, IncomeMonth, Payment, PaymentAllocation, Purchase,
)
from app.queries import installment_rows

router = APIRouter(prefix="/export", tags=["export"])

Table = tuple[list[str], list[list]]


def build_tables(db: Session, user_id: int) -> dict[str, Table]:
    cards = db.scalars(select(Card).where(Card.user_id == user_id).order_by(Card.id)).all()
    names = {c.id: c.name for c in cards}
    purchases = db.scalars(
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Card.user_id == user_id)
        .order_by(Purchase.purchase_date, Purchase.id)
    ).all()
    sub = installment_rows(user_id).subquery()
    installments = db.execute(select(sub).order_by(sub.c.due_date, sub.c.id)).mappings().all()
    payments = db.scalars(
        select(Payment)
        .join(Card, Card.id == Payment.card_id)
        .where(Card.user_id == user_id)
        .order_by(Payment.paid_on, Payment.id)
    ).all()
    allocations = db.execute(
        select(
            PaymentAllocation.id,
            PaymentAllocation.payment_id,
            PaymentAllocation.installment_id,
            PaymentAllocation.amount,
        )
        .join(Payment, Payment.id == PaymentAllocation.payment_id)
        .join(Card, Card.id == Payment.card_id)
        .where(Card.user_id == user_id)
        .order_by(PaymentAllocation.id)
    ).all()
    incomes = db.scalars(
        select(IncomeMonth).where(IncomeMonth.user_id == user_id).order_by(IncomeMonth.month)
    ).all()
    fixed = db.scalars(
        select(FixedExpense).where(FixedExpense.user_id == user_id).order_by(FixedExpense.id)
    ).all()
    fixed_records = db.scalars(
        select(FixedExpenseRecord)
        .join(FixedExpense, FixedExpense.id == FixedExpenseRecord.fixed_expense_id)
        .where(FixedExpense.user_id == user_id)
        .order_by(FixedExpenseRecord.month, FixedExpenseRecord.id)
    ).all()    

    allocated: dict[int, Decimal] = defaultdict(Decimal)
    for a in allocations:
        allocated[a.payment_id] += a.amount
    status_es = {"pending": "Pendiente", "partial": "Parcial", "paid": "Pagada"}

    return {
        "tarjetas": (
            ["ID", "Tarjeta", "Línea de crédito", "Día de corte", "Día de pago",
             "Utilizado cuenta", "TEA por defecto", "Estado"],
            [
                [c.id, c.name, c.credit_limit, c.cutoff_day, c.payment_day,
                 "Capital" if c.utilization_basis == "principal" else "Total a pagar",
                 c.default_tea, "Activa" if c.status == "active" else "Cerrada"]
                for c in cards
            ],
        ),
        "compras": (
            ["ID", "Tarjeta", "Fecha", "Categoría", "Descripción", "Monto", "Cuotas",
             "TEA", "Tipo", "Anulada"],
            [
                [p.id, names[p.card_id], p.purchase_date, p.category, p.description, p.amount,
                 p.installment_count, p.tea,
                 "Cashback" if p.entry_type == "cashback" else "Compra",
                 p.deleted_at.date() if p.deleted_at else ""]
                for p in purchases
            ],
        ),
        "cuotas": (
            ["ID cuota", "ID compra", "Tarjeta", "Descripción", "N° cuota", "Cuotas totales",
             "Capital", "Interés", "Total", "Pagado", "Pendiente", "Estado",
             "Fecha de corte", "Mes de facturación", "Vencimiento", "Ajustada a mano"],
            [
                [r["id"], r["purchase_id"], r["card_name"], r["description"], r["number"],
                 r["installment_count"], r["principal"], r["interest"], r["total"],
                 r["paid_amount"], r["pending_amount"], status_es[r["status"]],
                 r["cutoff_date"], r["billing_month"], r["due_date"], r["adjusted_manually"]]
                for r in installments
            ],
        ),
        "pagos": (
            ["ID", "Tarjeta", "Monto", "Fecha", "Nota", "Asignado", "Exceso"],
            [
                [p.id, names[p.card_id], p.amount, p.paid_on, p.note or "",
                 allocated[p.id], p.amount - allocated[p.id]]
                for p in payments
            ],
        ),
        "asignaciones": (
            ["ID", "ID pago", "ID cuota", "Monto"],
            [[a.id, a.payment_id, a.installment_id, a.amount] for a in allocations],
        ),
        "ingresos": (
            ["ID", "Mes", "Sueldo base", "Bono", "Tasa AFP", "EPS", "Gratificación", "CTS",
             "Otros ingresos"],
            [
                [m.id, m.month, m.base_salary, m.bonus, m.pension_rate, m.health_deduction,
                 m.gratification, m.cts, m.other_income]
                for m in incomes
            ],
        ),
        "gastos_fijos": (
            ["ID", "Nombre", "Tipo", "Monto estimado", "Activo"],
            [
                [f.id, f.name, "Servicio" if f.kind == "service" else "Suscripción",
                 f.estimated_amount, f.active]
                for f in fixed
            ],
        ),
        "registros_fijos": (
            ["ID gasto", "Mes", "Monto"],
            [[r.fixed_expense_id, r.month, r.amount] for r in fixed_records],
        ),
    }


def excel_value(value):
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, Decimal):
        return float(value)
    return value


def csv_value(value) -> str:
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value)


@router.get("/excel")
def export_excel(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, (headers, rows) in build_tables(db, user_id).items():
        sheet = workbook.create_sheet(title=name.capitalize())
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for row in rows:
            sheet.append([excel_value(v) for v in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return Response(
        content=buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="finanzas-{date.today()}.xlsx"'},
    )


@router.get("/csv/{table}")
def export_csv(
    table: str,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    tables = build_tables(db, user_id)
    if table not in tables:
        raise HTTPException(status_code=404, detail=f"Unknown table. Use one of: {', '.join(tables)}")
    headers, rows = tables[table]
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([csv_value(v) for v in row])
    # El BOM hace que Excel lea bien las tildes y la ñ.
    return Response(
        content=("\ufeff" + buffer.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{table}-{date.today()}.csv"'},
    )