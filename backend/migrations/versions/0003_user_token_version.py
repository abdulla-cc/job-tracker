"""add user.token_version for logout revocation

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-18

Each JWT carries the user's token_version; logging out bumps it, which makes
every token issued earlier fail validation. Existing users start at 0, and
tokens issued before this column existed count as version 0, so nobody is
signed out by the deploy.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.add_column(sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.drop_column("token_version")
