import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

import observability
from database import engine
from rate_limit import limiter, rate_limit_handler
from routers import ai, applications, auth, cv


observability.configure_logging()

app = FastAPI(
    title="Job Tracker API",
    description="Track job applications, with AI-assisted job-description analysis.",
    version="0.1.0",
)

# Added before CORS so CORS wraps it: even a 500 reaches the browser readable
observability.install(app)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)

# Configurable CORS origins (comma-separated, e.g. "http://localhost:5173,https://my-site.onrender.com")
cors_origins_raw = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000",
)
cors_origins = []
for origin in cors_origins_raw.split(","):
    origin = origin.strip()
    if not origin:
        continue
    cors_origins.append(origin)
    if not origin.startswith("http://") and not origin.startswith("https://"):
        cors_origins.append(f"https://{origin}")
        cors_origins.append(f"http://{origin}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|.*\.onrender\.com)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Request-ID"],  # readable by the frontend
)
for router in (auth.router, applications.router, cv.router, ai.router):
    app.include_router(router)


@app.get("/health")
def health():
    """Liveness and database check. Render uses this to decide if a deploy is healthy,
    so a wrong DATABASE_URL fails the deploy instead of taking the site down."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        observability.logger.exception("health check: database unreachable")
        return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
    return {"status": "ok", "database": "ok"}
