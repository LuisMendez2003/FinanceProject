from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CardCreate(BaseModel):
    name: str = Field(min_length=1)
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
    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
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
    installments: list[InstallmentOut]