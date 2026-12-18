import os
from pathlib import Path
from sqlmodel import create_engine, Session

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///job_tracker.db")

# Pin the psycopg2 driver explicitly. SQLAlchemy 2.1 maps a bare postgresql://
# to psycopg (v3), which isn't installed. Also handles Heroku-style postgres://.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(prefix):]
        break

# SQLite-specific configuration
connect_args = {}
if DATABASE_URL.startswith("postgresql"):
    # Fail fast instead of hanging if the database is paused or unreachable
    connect_args["connect_timeout"] = 10
if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

    # Ensure directory exists if storing in a subfolder (e.g. /app/data/job_tracker.db)
    db_path = DATABASE_URL.replace("sqlite:///", "")
    if "/" in db_path or "\\" in db_path:
        parent_dir = Path(db_path).parent
        parent_dir.mkdir(parents=True, exist_ok=True)

# The schema is managed by Alembic: run `python migrate.py` before starting the API.
engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args=connect_args,
    pool_pre_ping=True,  # drop connections the database closed while idle
)


def get_session():
    with Session(engine) as session:
        yield session
