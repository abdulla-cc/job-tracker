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

DEFAULT_DEV_ORIGINS = (
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"
)


def parse_cors_origins(raw: str) -> list[str]:
    """Turn the comma-separated CORS_ORIGINS setting into exact origins.

    A bare host (what Render's fromService gives us, e.g. "my-site.onrender.com")
    is expanded to its https:// origin. Wildcards are not supported on purpose:
    only the sites listed here may call the API from a browser.
    """
    origins = []
    for item in raw.split(","):
        item = item.strip().rstrip("/")
        if not item:
            continue
        origins.append(item if item.startswith(("http://", "https://")) else f"https://{item}")
    return origins


CORS_ORIGINS = parse_cors_origins(os.getenv("CORS_ORIGINS", DEFAULT_DEV_ORIGINS))
observability.logger.info("cors origins", extra={"fields": {"origins": CORS_ORIGINS}})

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,  # the API uses bearer tokens, not cookies
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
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
