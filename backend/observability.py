"""Structured JSON logs with a request ID on every line.

Each request gets an ID (the caller's X-Request-ID if it looks safe, otherwise
a new one). It is returned in the X-Request-ID response header and attached to
every log line written while handling that request, so one failing request can
be traced through the logs, and a user can quote the ID from an error message.
"""
import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

logger = logging.getLogger("app")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def _stamp_request_id(factory):
    """Capture the current request ID when a log record is created, not when it's printed."""
    def make_record(*args, **kwargs):
        record = factory(*args, **kwargs)
        record.request_id = request_id_var.get()
        return record
    make_record.stamps_request_id = True
    return make_record


def configure_logging() -> None:
    factory = logging.getLogRecordFactory()
    if not getattr(factory, "stamps_request_id", False):
        logging.setLogRecordFactory(_stamp_request_id(factory))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    # Our middleware writes one structured line per request instead
    logging.getLogger("uvicorn.access").disabled = True


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                # Unhandled bug: log the traceback, return a 500 the user can quote
                logger.exception("unhandled error", extra={"fields": {"path": request.url.path}})
                response = JSONResponse(
                    status_code=500,
                    content={"detail": f"Something went wrong on our side. Reference: {request_id}"},
                )
            response.headers["X-Request-ID"] = request_id
            if request.url.path != "/health":  # Render polls this every few seconds
                logger.info(
                    "request",
                    extra={"fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                        "client": request.client.host if request.client else None,
                    }},
                )
            return response
        finally:
            request_id_var.reset(token)
