from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class CardCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    credit_limit: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    cutoff_day: int = Field(ge=1, le=31)
    payment_day: int = Field(ge=1, le=31)
    utilization_basis: Literal["principal", "total"] = "total"
    default_tea: Decimal = Field(default=Decimal("0"), ge=0)


class CardOut(CardCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str


class PurchaseCreate(BaseModel):
    card_id: int
    purchase_date: date
    category: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1, max_length=60)
    amount: Decimal = Field(max_digits=12, decimal_places=2)
    installment_count: int = Field(default=1, ge=1, le=60)
    tea: Decimal | None = Field(default=None, ge=0)
    entry_type: Literal["purchase", "cashback"] = "purchase"

    @model_validator(mode="after")
    def check_amount_rules(self):
        if self.entry_type == "purchase" and self.amount <= 0:
            raise ValueError("amount must be positive for a purchase")
        if self.entry_type == "cashback":
            if self.amount >= 0:
                raise ValueError("amount must be negative for a cashback")
            if self.installment_count != 1:
                raise ValueError("a cashback must have a single installment")
        return self


class InstallmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    principal: Decimal
    interest: Decimal
    total: Decimal
    cutoff_date: date
    billing_month: date
    due_date: date
    adjusted_manually: bool


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    card_id: int
    purchase_date: date
    category: str
    description: str
    amount: Decimal
    installment_count: int
    tea: Decimal
    entry_type: str
    deleted_at: datetime | None = None
    installments: list[InstallmentOut]

class InstallmentRowOut(BaseModel):
    id: int
    purchase_id: int
    description: str
    installment_count: int
    card_id: int
    card_name: str
    number: int
    principal: Decimal
    interest: Decimal
    total: Decimal
    paid_amount: Decimal
    pending_amount: Decimal
    status: Literal["pending", "partial", "paid"]
    cutoff_date: date
    billing_month: date
    due_date: date
    adjusted_manually: bool


class CardSummary(BaseModel):
    id: int
    name: str
    status: str
    credit_limit: Decimal
    used: Decimal
    available: Decimal
    usage_pct: Decimal | None
    over_recommended: bool


class PendingCell(BaseModel):
    card_id: int
    card_name: str
    amount: Decimal


class PendingMonth(BaseModel):
    billing_month: date
    cards: list[PendingCell]
    total: Decimal


class PendingReport(BaseModel):
    months: list[PendingMonth]
    card_totals: list[PendingCell]
    grand_total: Decimal

class CardUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    credit_limit: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    cutoff_day: int | None = Field(default=None, ge=1, le=31)
    payment_day: int | None = Field(default=None, ge=1, le=31)
    utilization_basis: Literal["principal", "total"] | None = None
    default_tea: Decimal | None = Field(default=None, ge=0)
    status: Literal["active", "closed"] | None = None


class PurchaseUpdate(BaseModel):
    card_id: int | None = None
    purchase_date: date | None = None
    category: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, min_length=1, max_length=60)
    amount: Decimal | None = Field(default=None, max_digits=12, decimal_places=2)
    installment_count: int | None = Field(default=None, ge=1, le=60)
    tea: Decimal | None = Field(default=None, ge=0)


class InstallmentUpdate(BaseModel):
    principal: Decimal | None = Field(default=None, max_digits=12, decimal_places=2)
    interest: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def at_least_one(self):
        if self.principal is None and self.interest is None:
            raise ValueError("send principal, interest or both")
        return self


class AllocationIn(BaseModel):
    installment_id: int
    amount: Decimal = Field(max_digits=12, decimal_places=2)

    @field_validator("amount")
    @classmethod
    def not_zero(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("amount cannot be zero")
        return value


class PaymentCreate(BaseModel):
    card_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    paid_on: date
    note: str | None = Field(default=None, max_length=200)
    allocations: list[AllocationIn] = []
    use_excess: bool = False


class AllocateRequest(BaseModel):
    allocations: list[AllocationIn] = Field(min_length=1)
    use_excess: bool = False


class PayInstallments(BaseModel):
    installment_ids: list[int] = Field(min_length=1)
    paid_on: date | None = None
    note: str | None = Field(default=None, max_length=200)


class PayMonth(BaseModel):
    card_id: int
    billing_month: date
    paid_on: date | None = None
    note: str | None = Field(default=None, max_length=200)


class AllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: int
    installment_id: int
    amount: Decimal


class PaymentOut(BaseModel):
    id: int
    card_id: int
    amount: Decimal
    paid_on: date
    note: str | None
    allocated: Decimal
    excess: Decimal
    allocations: list[AllocationOut]


class PurchaseBulkCreate(BaseModel):
    items: list[PurchaseCreate] = Field(min_length=1, max_length=200)


class IncomeYearCreate(BaseModel):
    year: int = Field(ge=2000, le=2100)
    base_salary: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    bonus: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    pension_rate: Decimal = Field(ge=0, le=1, max_digits=5, decimal_places=4)
    health_deduction: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)


class IncomeUpdate(BaseModel):
    base_salary: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    bonus: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    pension_rate: Decimal | None = Field(default=None, ge=0, le=1, max_digits=5, decimal_places=4)
    health_deduction: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    gratification: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    cts: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    other_income: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class IncomeOut(BaseModel):
    id: int
    month: date
    base_salary: Decimal
    bonus: Decimal
    pension_rate: Decimal
    health_deduction: Decimal
    gratification: Decimal
    cts: Decimal
    other_income: Decimal
    gross: Decimal
    pension: Decimal
    net: Decimal


class FixedExpenseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["service", "subscription"]
    estimated_amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class FixedExpenseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    kind: Literal["service", "subscription"] | None = None
    estimated_amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    active: bool | None = None


class FixedExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str
    estimated_amount: Decimal
    active: bool


class RecordUpsert(BaseModel):
    month: date
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class FixedSummaryItem(BaseModel):
    id: int
    name: str
    kind: str
    estimated_amount: Decimal
    actual_amount: Decimal | None
    amount: Decimal


class FixedSummary(BaseModel):
    month: date
    items: list[FixedSummaryItem]
    total_services: Decimal
    total_subscriptions: Decimal
    total: Decimal