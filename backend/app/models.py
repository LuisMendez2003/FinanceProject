from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    MetaData,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    token_version: Mapped[int] = mapped_column(server_default=text("0"))    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Card(Base):
    __tablename__ = "cards"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_cards_user_id_name"),
        CheckConstraint("cutoff_day BETWEEN 1 AND 31", name="cutoff_day_range"),
        CheckConstraint("payment_day BETWEEN 1 AND 31", name="payment_day_range"),
        CheckConstraint(
            "utilization_basis IN ('principal', 'total')", name="utilization_basis_valid"
        ),
        CheckConstraint("status IN ('active', 'closed')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(Text)
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    cutoff_day: Mapped[int] = mapped_column(SmallInteger)
    payment_day: Mapped[int] = mapped_column(SmallInteger)
    utilization_basis: Mapped[str] = mapped_column(Text, server_default=text("'total'"))
    default_tea: Mapped[Decimal] = mapped_column(Numeric(7, 4), server_default=text("0"))
    status: Mapped[str] = mapped_column(Text, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Purchase(Base):
    __tablename__ = "purchases"
    __table_args__ = (
        CheckConstraint("installment_count >= 1", name="installment_count_positive"),
        CheckConstraint(
            "(entry_type = 'purchase' AND amount > 0) "
            "OR (entry_type = 'cashback' AND amount < 0)",
            name="entry_type_amount_sign",
        ),
        CheckConstraint("entry_type IN ('purchase', 'cashback')", name="entry_type_valid"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    card_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cards.id"))
    purchase_date: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    installment_count: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    tea: Mapped[Decimal] = mapped_column(Numeric(7, 4), server_default=text("0"))
    entry_type: Mapped[str] = mapped_column(Text, server_default=text("'purchase'"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    installments: Mapped[list["Installment"]] = relationship(order_by="Installment.number")


class Installment(Base):
    __tablename__ = "installments"
    __table_args__ = (
        UniqueConstraint("purchase_id", "number", name="uq_installments_purchase_id_number"),
        CheckConstraint("number >= 1", name="number_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    purchase_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("purchases.id"))
    number: Mapped[int] = mapped_column(SmallInteger)
    principal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    interest: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), Computed("principal + interest", persisted=True)
    )
    cutoff_date: Mapped[date] = mapped_column(Date)
    billing_month: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    adjusted_manually: Mapped[bool] = mapped_column(server_default=text("false"))


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    card_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cards.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    paid_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"
    __table_args__ = (CheckConstraint("amount <> 0", name="amount_nonzero"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    payment_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("payments.id"))
    installment_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("installments.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))

class IncomeMonth(Base):
    __tablename__ = "income_months"
    __table_args__ = (
        UniqueConstraint("user_id", "month", name="uq_income_months_user_id_month"),
        CheckConstraint("EXTRACT(DAY FROM month) = 1", name="month_is_first_day"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    month: Mapped[date] = mapped_column(Date)
    base_salary: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    bonus: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    pension_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), server_default=text("0"))
    health_deduction: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    gratification: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    cts: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    other_income: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))


class FixedExpense(Base):
    __tablename__ = "fixed_expenses"
    __table_args__ = (
        CheckConstraint("kind IN ('service', 'subscription')", name="kind_valid"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    estimated_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class FixedExpenseRecord(Base):
    __tablename__ = "fixed_expense_records"
    __table_args__ = (
        UniqueConstraint(
            "fixed_expense_id", "month", name="uq_fixed_expense_records_expense_id_month"
        ),
        CheckConstraint("amount >= 0", name="amount_non_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    fixed_expense_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("fixed_expenses.id"))
    month: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))