from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from app import models  # noqa: F401 — register ORM tables before metadata initialisation.
from app.db import engine
from app.domain.seats import applicant_can_apply_for_seat, list_seats
from app.routes.auth import router as auth_router
from app.routes.automation import router as automation_router
from app.routes.governance import router as governance_router
from app.routes.organisation import router as organisation_router
from app.routes.reporting import router as reporting_router
from app.routes.responsibilities import router as responsibilities_router
from app.routes.work import router as work_router
from app.routes.foundry_integration import router as foundry_integration_router
from app.settings import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Schema changes are applied explicitly with `alembic upgrade head`.
    # API startup must never mutate the production schema implicitly.
    if not inspect(engine).has_table("alembic_version"):
        raise RuntimeError("Database migrations are not installed. Run `alembic upgrade head` before starting the API.")
    yield


app = FastAPI(
    title="NEXORA Interactive Studios — High Council API",
    version="0.3.0",
    description="Private organisational governance API for NEXORA Interactive Studios.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Chair-Bootstrap-Token", "X-Automation-Job-Token"],
)
app.include_router(auth_router)
app.include_router(governance_router)
app.include_router(organisation_router)
app.include_router(reporting_router)
app.include_router(responsibilities_router)
app.include_router(work_router)
app.include_router(foundry_integration_router)
app.include_router(automation_router)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    # Preserve the established API service identifier for existing monitors
    # and health-check consumers, even though the UI and API now share one host.
    return {"status": "ok", "service": "nexora-high-council-api"}


@app.get("/api/v1/public/config", tags=["public"])
async def get_public_config() -> dict[str, str]:
    """Expose non-secret product navigation configuration to the public website."""
    return {"nexora_app_url": settings.nexora_app_url}


@app.get("/api/v1/seats", tags=["council"])
async def get_council_seats() -> dict[str, object]:
    return {"count": 6, "seats": list_seats()}


@app.get("/api/v1/eligibility/{seat_number}", tags=["membership"])
async def check_seat_eligibility(seat_number: int, has_desktop: bool) -> dict[str, object]:
    if seat_number not in range(1, 7):
        raise HTTPException(status_code=404, detail="Council seat not found")
    allowed = applicant_can_apply_for_seat(has_desktop, seat_number)
    return {
        "seat_number": seat_number,
        "has_desktop": has_desktop,
        "eligible": allowed,
        "reason": None if allowed else "A laptop or desktop is required for this technical seat.",
    }


# The production container includes the compiled React/Vite application here.
# Keeping this conditional lets API-only unit tests import the app without a
# frontend build, while the deployed image serves UI and API from one origin.
web_dist = Path(__file__).resolve().parent / "static"
if web_dist.is_dir() and (web_dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
