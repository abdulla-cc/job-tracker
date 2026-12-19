# ADR 0001: Move the database from Render Postgres to Supabase

- Status: accepted
- Context: The app's Render free-tier Postgres expired and the API crash-looped (see the [postmortem](../postmortems/2026-12-database-expiry.md)). Render's free database is time-limited, so rebuilding it would only repeat the outage.
- Decision: Use a Supabase free Postgres project, connected through the **Session pooler** URL.
- Why Supabase: no expiry date on the free project, standard Postgres (no code change beyond the connection string), and a dashboard to inspect data.
- Why the Session pooler: the direct connection host is IPv6-only on the free tier as far as I know, and Render's network needed IPv4. The pooler works over IPv4 and keeps session semantics SQLAlchemy expects (the transaction pooler does not support prepared statements the same way).
- Consequences / tradeoffs:
  - Free projects can pause after a period of inactivity and have a small storage cap, so this is fine for a portfolio app, not for production data.
  - A password containing `@` must be percent-encoded (`%40`) in `DATABASE_URL`, or the URL parses the wrong host. This caused two failed deploys.
  - The connection string is a secret held only in Render's environment, never in the repo.
  - The API sets `connect_timeout=10` and `pool_pre_ping` so a paused or unreachable database fails fast and `/health` reports 503.
- Alternatives considered: paying for Render Postgres (cost for a demo app); SQLite on a disk (no persistent disk on the free tier).
