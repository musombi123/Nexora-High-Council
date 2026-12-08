from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.domain.seats import applicant_can_apply_for_seat, list_seats

app = FastAPI(
    title="Nexora Systems — High Council API",
    version="0.1.0",
    description="Private organisational governance API for Nexora Systems.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "nexora-high-council-api"}


@app.get("/api/v1/seats", tags=["council"])
async def get_council_seats() -> dict[str, object]:
    return {"count": 6, "seats": list_seats()}


@app.get("/api/v1/eligibility/{seat_number}", tags=["membership"])
async def check_seat_eligibility(seat_number: int, has_desktop: bool) -> dict[str, object]:
    allowed = applicant_can_apply_for_seat(has_desktop, seat_number)
    if seat_number not in range(1, 7):
        raise HTTPException(status_code=404, detail="Council seat not found")
    return {
        "seat_number": seat_number,
        "has_desktop": has_desktop,
        "eligible": allowed,
        "reason": None if allowed else "A laptop or desktop is required for this technical seat.",
    }
