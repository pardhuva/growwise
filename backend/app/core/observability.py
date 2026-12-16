"""Request logs and safe error responses.

One JSON line per request, on standard output. Logs never contain request
bodies, query strings, tokens or email addresses.
"""

import json
import logging
import sys
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("growwise")


class JsonFormatter(logging.Formatter):
    """Write each record as one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "message": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging() -> None:
    """Send Growwise logs to standard output as JSON."""
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


async def _log_request(request: Request, call_next):
    request_id = uuid4().hex[:12]
    started = perf_counter()
    failed = False
    try:
        response = await call_next(request)
    except Exception:
        failed = True
        response = JSONResponse(
            status_code=500,
            content={
                "detail": f"Something went wrong on our side. Reference: {request_id}"
            },
        )
        # SQLAlchemy puts parameter values in its messages, so the traceback is
        # logged only after `hide_parameters` is set on the engine.
        logger.error(
            "Unhandled error", exc_info=True, extra={"fields": {"request_id": request_id}}
        )

    route = request.scope.get("route")
    logger.log(
        logging.ERROR if failed else logging.INFO,
        "request",
        extra={
            "fields": {
                "request_id": request_id,
                "method": request.method,
                # The route's pattern, so ids are not logged.
                "route": getattr(route, "path", "unmatched"),
                "status": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 1),
            }
        },
    )
    response.headers["X-Request-ID"] = request_id
    return response


async def _validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Report invalid fields without repeating the submitted values.

    The default response includes them, which would send a rejected password
    back, and fails on text that cannot be encoded.
    """
    errors = [
        {key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


def install_observability(app: FastAPI) -> None:
    configure_logging()
    app.middleware("http")(_log_request)
    app.add_exception_handler(RequestValidationError, _validation_error)
