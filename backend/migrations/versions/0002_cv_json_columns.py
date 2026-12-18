"""store CV sections as JSON columns

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-18

basecv.education / skills / experience / projects were text columns holding
JSON strings, so nothing stopped corrupt values reaching the AI code. They are
now real JSON columns. Existing rows are converted in place: each string is
parsed, and a value that is not valid JSON (or not a list) becomes an empty
list and the user is asked to re-save on the My CV page.
"""
import json
from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FIELDS = ("education", "skills", "experience", "projects")


def _as_list(value) -> list:
    try:
        parsed = json.loads(value) if isinstance(value, str) else value
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def upgrade() -> None:
    with op.batch_alter_table("basecv") as batch:
        for name in FIELDS:
            batch.add_column(sa.Column(f"{name}_json", sa.JSON(), nullable=True))

    table = sa.table(
        "basecv",
        sa.column("id", sa.Integer),
        *[sa.column(name, sa.Text) for name in FIELDS],
        *[sa.column(f"{name}_json", sa.JSON) for name in FIELDS],
    )
    bind = op.get_bind()
    for row in bind.execute(sa.select(table.c.id, *[table.c[name] for name in FIELDS])).fetchall():
        bind.execute(
            table.update()
            .where(table.c.id == row.id)
            .values({f"{name}_json": _as_list(getattr(row, name)) for name in FIELDS})
        )

    with op.batch_alter_table("basecv") as batch:
        for name in FIELDS:
            batch.drop_column(name)
        for name in FIELDS:
            batch.alter_column(
                f"{name}_json", new_column_name=name, existing_type=sa.JSON(), nullable=False
            )


def downgrade() -> None:
    with op.batch_alter_table("basecv") as batch:
        for name in FIELDS:
            batch.add_column(sa.Column(f"{name}_text", sa.Text(), nullable=True))

    table = sa.table(
        "basecv",
        sa.column("id", sa.Integer),
        *[sa.column(name, sa.JSON) for name in FIELDS],
        *[sa.column(f"{name}_text", sa.Text) for name in FIELDS],
    )
    bind = op.get_bind()
    for row in bind.execute(sa.select(table.c.id, *[table.c[name] for name in FIELDS])).fetchall():
        bind.execute(
            table.update()
            .where(table.c.id == row.id)
            .values({f"{name}_text": json.dumps(getattr(row, name) or []) for name in FIELDS})
        )

    with op.batch_alter_table("basecv") as batch:
        for name in FIELDS:
            batch.drop_column(name)
        for name in FIELDS:
            batch.alter_column(
                f"{name}_text",
                new_column_name=name,
                existing_type=sa.Text(),
                type_=sqlmodel.sql.sqltypes.AutoString(),
                nullable=False,
            )
