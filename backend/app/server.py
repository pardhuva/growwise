"""The deployed application: the API under /api, and the built frontend elsewhere.

Serving both from one address means the browser never needs cross-site access,
and one container is enough. In development, Vite plays this part instead.

Run: uvicorn app.server:server
"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import app_settings
from app.main import app as api
from app.main import lifespan

MAX_BODY_BYTES = 1_000_000

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def create_server(frontend_dir: Path) -> FastAPI:
    """Build the server for a folder holding the built frontend."""
    frontend_dir = frontend_dir.resolve()
    index = frontend_dir / "index.html"
    if not index.is_file():
        raise RuntimeError(f"No built frontend at {frontend_dir}. Run `npm run build`.")

    # The mounted API's own lifespan does not run, so it is passed on here.
    server = FastAPI(
        lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )

    @server.middleware("http")
    async def protect(request: Request, call_next):
        length = request.headers.get("content-length")
        if "transfer-encoding" in request.headers or (
            length and (not length.isdecimal() or int(length) > MAX_BODY_BYTES)
        ):
            response = JSONResponse(
                status_code=413, content={"detail": "The request is too large"}
            )
        else:
            response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if app_settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    server.mount("/api", api)
    # These file names contain a hash of their content, so they never go stale.
    server.mount("/assets", StaticFiles(directory=frontend_dir / "assets"))

    @server.get("/{path:path}")
    def page(path: str):
        """Return a frontend file, or the app itself for any page address."""
        file = (frontend_dir / path).resolve()
        if path and file.is_relative_to(frontend_dir) and file.is_file():
            return FileResponse(file)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return server


def __getattr__(name: str) -> FastAPI:
    """Create `server` when it is first asked for, so importing needs no build."""
    if name == "server":
        return create_server(Path(app_settings.FRONTEND_DIST))
    raise AttributeError(name)
