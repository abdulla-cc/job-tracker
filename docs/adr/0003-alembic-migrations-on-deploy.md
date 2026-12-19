# ADR 0003: Alembic migrations, run automatically before the API starts

- Status: accepted
- Context: The schema was created with `SQLModel.metadata.create_all()`, which never alters existing tables. Any column change meant editing the production database by hand.
- Decision: Manage the schema with Alembic. The API start command is `python migrate.py && uvicorn ...`. `migrate.py` stamps a pre-Alembic database at baseline `0001` (so the live data is not recreated), then upgrades to head.
- Why automatic: no manual step to forget. If a migration fails, the deploy fails and Render keeps serving the previous version, so a bad migration does not take the site down.
- Consequences:
  - A migration must be backward compatible with the previous code for the short overlap during deploys (add nullable columns first; drop later).
  - Migrations are tested: a fresh database, a pre-Alembic database with data, a downgrade/upgrade round trip, and `alembic check` (models and migrations agree). Data-changing ones (CV text to JSON) were also run on Postgres.
  - Only one API instance should migrate at a time; fine for one instance, revisit before scaling out.
- Alternatives considered: running `create_all` on boot (cannot alter tables); a manual migrate step (easy to forget, causes downtime when missed).
