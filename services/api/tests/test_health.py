from fastapi.testclient import TestClient

from app.domain.seats import COUNCIL_SEATS, applicant_can_apply_for_seat
from app.main import app

client = TestClient(app)


def test_health_returns_service_status() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "nexora-high-council-api",
    }


def test_council_has_exactly_six_ordered_seats() -> None:
    assert len(COUNCIL_SEATS) == 6
    assert [seat.number for seat in COUNCIL_SEATS] == [1, 2, 3, 4, 5, 6]


def test_only_research_is_open_to_applicants_without_desktop() -> None:
    assert applicant_can_apply_for_seat(False, 6)
    for seat_number in range(1, 6):
        assert not applicant_can_apply_for_seat(False, seat_number)


def test_desktop_applicant_can_apply_for_all_seats() -> None:
    for seat_number in range(1, 7):
        assert applicant_can_apply_for_seat(True, seat_number)


def test_unknown_seat_is_not_eligible() -> None:
    assert not applicant_can_apply_for_seat(True, 7)


def test_seat_endpoint_returns_fixed_council_structure() -> None:
    response = client.get("/api/v1/seats")
    assert response.status_code == 200
    assert response.json()["count"] == 6
    assert len(response.json()["seats"]) == 6


def test_phone_only_applicant_is_blocked_from_engine_seat() -> None:
    response = client.get("/api/v1/eligibility/1?has_desktop=false")
    assert response.status_code == 200
    assert response.json()["eligible"] is False


def test_phone_only_applicant_can_apply_for_research() -> None:
    response = client.get("/api/v1/eligibility/6?has_desktop=false")
    assert response.status_code == 200
    assert response.json()["eligible"] is True
