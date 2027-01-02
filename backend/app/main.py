"""FastAPI main application entrypoint for DriveGuard AI-IoT."""
from __future__ import annotations

<<<<<<< HEAD
import asyncio

=======
>>>>>>> 37221cf23f71980bd0ec2da287826746cdbd4ef0
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.logging_config import configure_logging
from app.routers import (
    accidents,
    admin,
    analytics,
    auth,
    drivers,
    monitoring,
    notifications,
    resources,
    routing,
    sensors,
    severity,
    vehicles,
    ws,
)
<<<<<<< HEAD
from app.routers import safety
=======
>>>>>>> 37221cf23f71980bd0ec2da287826746cdbd4ef0
from app.seed import seed_database
from app.websocket_manager import ws_manager

settings = get_settings()
configure_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting %s (env=%s)", settings.app_name, settings.environment)
    # Create tables if missing (production should run `alembic upgrade head` beforehand)
    try:
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_database(db)
    except Exception as exc:
        logger.error("Database initialization failed during startup: %s", exc)
        raise
<<<<<<< HEAD
    escalation = asyncio.create_task(safety.escalation_loop())
    yield
    escalation.cancel()
=======
    yield
>>>>>>> 37221cf23f71980bd0ec2da287826746cdbd4ef0
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Integrated AI-IoT Framework for Driver Monitoring, Accident Detection, "
        "Preliminary Severity Triage, Resource Selection, Route Optimization, "
        "and Emergency Response."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed", "errors": exc.errors()},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


@app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = False
    dialect = engine.dialect.name
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception as exc:
        logger.warning("Health DB check failed: %s", exc)
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "environment": settings.environment,
        "database_connected": db_ok,
        "database_dialect": dialect,
        "active_ws_connections": ws_manager.active_count(),
    }


for r in (
    auth.router,
    drivers.router,
    vehicles.router,
    monitoring.router,
    sensors.router,
    accidents.router,
    severity.router,
    resources.router,
    routing.router,
    notifications.router,
    analytics.router,
    admin.router,
    ws.router,
):
    app.include_router(r)
<<<<<<< HEAD
app.include_router(safety.router)
=======
>>>>>>> 37221cf23f71980bd0ec2da287826746cdbd4ef0
