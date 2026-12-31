from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from app.core.config import settings
from app.api.v1.routes import router as api_router
from app.db.session import Base, engine
from app.models import *
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="MIZANIFY - Humanitarian Assistance Platform API",
        docs_url="/docs" if settings.DEBUG or settings.ENVIRONMENT != "production" else None,
        redoc_url="/redoc" if settings.DEBUG or settings.ENVIRONMENT != "production" else None,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Create tables
    @app.on_event("startup")
    def startup():
        logger.info("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        from app.db.seed_demo import seed_demo_users
        seed_demo_users()
        logger.info("Database tables created")

    # Include API routes (legacy router first: its /households/{id} and
    # /households/{id}/members routes keep matching before POP-003 routes)
    app.include_router(api_router, prefix="/api/v1")
    from app.api.v1.population_routes import router as population_router
    app.include_router(population_router, prefix="/api/v1")

    # LAN-002: serve the frontend production build same-origin when present.
    # API routes above keep priority; unknown /api/* paths stay JSON 404 and
    # every other GET falls back to the SPA (index.html) or a dist asset.
    import os as _os
    _backend_dir = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    _dist_dir = settings.FRONTEND_DIST_DIR or _os.path.join(
        _os.path.dirname(_backend_dir), "frontend", "dist")
    _index_file = _os.path.join(_dist_dir, "index.html")
    if _os.path.isfile(_index_file):
        logger.info("Serving frontend build from %s", _dist_dir)

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            if (full_path == "api" or full_path.startswith("api/")
                    or full_path.startswith("docs") or full_path == "redoc"
                    or full_path == "openapi.json"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            _root = _os.path.normpath(_dist_dir)
            _candidate = _os.path.normpath(_os.path.join(_root, full_path)) if full_path else _index_file
            if _candidate.startswith(_root) and _os.path.isfile(_candidate):
                if _candidate == _index_file:
                    return FileResponse(_candidate, headers={"Cache-Control": "no-cache"})
                return FileResponse(_candidate)
            return FileResponse(_index_file, headers={"Cache-Control": "no-cache"})
    else:
        logger.info("No frontend build at %s; API-only mode", _dist_dir)

        @app.get("/")
        def root():
            return {"name": settings.APP_NAME, "version": settings.APP_VERSION, "status": "running"}

    import os, logging
    _default_log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
    log_dir = settings.LOG_DIR or _default_log_dir
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, 'provider_diagnostics.log')
    fh = logging.FileHandler(log_path, encoding='utf-8')
    fh.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    diag = logging.getLogger('provider_diagnostics')
    diag.setLevel(logging.ERROR)
    diag.addHandler(fh)

    return app


app = create_app()


# Vercel serverless: startup events may not fire, so init at import time.
try:
    Base.metadata.create_all(bind=engine)
    from app.db.seed_demo import seed_demo_users as _seed
    _seed()
except Exception:
    logger.exception("Import-time DB init failed")
