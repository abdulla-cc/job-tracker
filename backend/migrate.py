"""Bring the database schema up to date. Run before starting the API.

    python migrate.py

Databases created by the old create_all() startup already have the baseline
tables but no Alembic history. Those are stamped at the baseline revision
(recorded as applied, nothing executed) so the existing data is untouched,
then any newer migrations run as normal.
"""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from database import engine

BASELINE = "0001"


def main() -> None:
    config = Config(str(Path(__file__).with_name("alembic.ini")))
    tables = set(inspect(engine).get_table_names())

    if "user" in tables and "alembic_version" not in tables:
        print(f"Existing schema without migration history: stamping baseline {BASELINE}")
        command.stamp(config, BASELINE)

    command.upgrade(config, "head")


if __name__ == "__main__":
    main()
