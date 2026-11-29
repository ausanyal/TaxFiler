"""TaxFiler FastAPI Application Entrypoint & Cloud Run SPA Server."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from backend._compat import (
    CORSMiddleware,
    FastAPI,
    FileResponse,
    HTTPException,
    JSONResponse,
    serve_stdlib_http,
)

from backend import __version__
from backend.routers.documents_and_ai import router as docs_ai_router
from backend.routers.meta import router as meta_router
from backend.routers.tax import router as tax_router

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

app = FastAPI(
    title="TaxFiler API",
    description=(
        "Deterministic Multi-Country Tax Filing, Past Return Auditing, Document Scanning, "
        "Notice Decoding & Real-Time Internet-Grounded Tax Law Copilot."
    ),
    version=__version__,
)

# Enable CORS for local Vite dev (http://localhost:5173 / 127.0.0.1:5173) & Cloud Run previews
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(meta_router)
app.include_router(tax_router)
app.include_router(docs_ai_router)


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa_or_static(full_path: str) -> Any:
    """Serve compiled React SPA from `frontend/dist` with `index.html` fallback for non-`/api` routes."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail=f"API route '/{full_path}' not found.")

    if FRONTEND_DIST.is_dir():
        dist_root = FRONTEND_DIST.resolve()
        if full_path:
            candidate = (dist_root / full_path).resolve()
            try:
                candidate.relative_to(dist_root)
                if candidate.is_file():
                    if candidate.name == "index.html":
                        return FileResponse(
                            candidate,
                            headers={
                                "Cache-Control": "no-cache, no-store, must-revalidate",
                                "Pragma": "no-cache",
                                "Expires": "0",
                            },
                        )
                    return FileResponse(candidate)
            except ValueError:
                raise HTTPException(status_code=404, detail="Not found.")

        index_html = dist_root / "index.html"
        if index_html.is_file():
            return FileResponse(
                index_html,
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Pragma": "no-cache",
                    "Expires": "0",
                },
            )

    return JSONResponse(
        status_code=200,
        content={
            "service": "TaxFiler API",
            "status": "running",
            "docs": "/docs",
            "health": "/api/health",
            "note": "Frontend SPA bundle (`frontend/dist`) not built yet; API endpoints are active.",
        },
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    try:
        import uvicorn  # type: ignore

        uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False)
    except ImportError:
        serve_stdlib_http(app, host="0.0.0.0", port=port)
