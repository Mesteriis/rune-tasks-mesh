from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def mount_frontend(app: FastAPI, *, frontend_dist: Path = FRONTEND_DIST) -> None:
    index_path = frontend_dist / "index.html"
    assets_path = frontend_dist / "assets"
    if not index_path.is_file() or not assets_path.is_dir():
        return

    app.mount("/assets", StaticFiles(directory=assets_path), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def read_frontend_index() -> HTMLResponse:
        return HTMLResponse(index_path.read_text(encoding="utf-8"))

    @app.get("/{path:path}", include_in_schema=False)
    async def read_frontend_route(path: str) -> HTMLResponse:
        if path.startswith(("api/", "docs", "openapi.json", "redoc", "metrics")):
            return HTMLResponse(status_code=404)
        return HTMLResponse(index_path.read_text(encoding="utf-8"))


__all__ = ["FRONTEND_DIST", "mount_frontend"]
