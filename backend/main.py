from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import models  # noqa: F401 - registers tables on SQLModel.metadata
from database import create_db_and_tables
from routers import ai, applications, auth, cv


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(
    title="Job Tracker API",
    description="Track job applications, with AI-assisted job-description analysis.",
    version="0.1.0",
    lifespan=lifespan,
)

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
    expose_headers=["X-Total-Count"],  # let browsers read the list total
)
for router in (auth.router, applications.router, cv.router, ai.router):
    app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
