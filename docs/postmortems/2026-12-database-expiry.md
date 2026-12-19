# Postmortem: the app stopped working after the Render database expired

- Date: December 2026. Exact times were not recorded.
- Impact: Every API request that touched the database failed, so nobody could sign in or use the board. The frontend showed generic errors.
- Detection: A manual attempt to use the app. There was no monitoring or health check that tested the database.

## Timeline (order of events)

1. The app stopped working. The API logs showed `could not translate host name "dpg-…"`: the database host no longer existed. Render's free Postgres had expired and been removed.
2. Decision: move to Supabase instead of re-creating a database that would expire again ([ADR 0001](../adr/0001-move-database-to-supabase.md)).
3. First deploy on Supabase failed with a driver error: a bare `postgresql://` URL was not mapped to the installed driver. Fixed in `database.py`.
4. Next deploys failed with a host name error containing the password's tail. The password contained `@`, so the URL parser split at the wrong place. Fixed by percent-encoding it as `%40`.
5. The app recovered. Existing users were unaffected only to the extent that data in the expired database was gone; the app was restarted on a fresh schema.

## Root causes

- **Technical:** a free-tier database with an expiry date was the system of record, and nothing warned about the expiry.
- **Process:** no health check covered the database, so the failure was found by hand. Secrets with special characters were not documented, causing two extra failed deploys.

## What went well

- Logs named the exact failing host, which pointed straight at the cause.
- The fix was configuration, not code redesign.

## What went poorly

- Data in the expired database was not recoverable.
- Two deploys were spent on URL formatting.

## Follow-ups

| Action | Status |
|---|---|
| `/health` runs `SELECT 1` and returns 503 when the database is down | Done |
| Database connect timeout and `pool_pre_ping` so failures are fast and visible | Done |
| Document the `%40` rule for passwords in `DATABASE_URL` | Done (README, ADR 0001) |
| JSON logs with request IDs so failures can be traced | Done |
| External uptime check that calls `/health` | Not done; a free monitor pointed at `/health` would also keep the free tier awake |
| Backups of the Supabase database | Not done; free tier has limited retention, so periodic `pg_dump` is advisable before real data is stored |
