"""allow credit allocations

Revision ID: c93f0ff6f162
Revises: cb6aa6f305de
Create Date: 2026-11-26 13:38:00.653787

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c93f0ff6f162'
down_revision: Union[str, Sequence[str], None] = 'cb6aa6f305de'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute(
        "ALTER TABLE payment_allocations "
        "DROP CONSTRAINT ck_payment_allocations_amount_positive"
    )
    op.execute(
        "ALTER TABLE payment_allocations "
        "ADD CONSTRAINT ck_payment_allocations_amount_nonzero CHECK (amount <> 0)"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE payment_allocations "
        "DROP CONSTRAINT ck_payment_allocations_amount_nonzero"
    )
    op.execute(
        "ALTER TABLE payment_allocations "
        "ADD CONSTRAINT ck_payment_allocations_amount_positive CHECK (amount > 0)"
    )