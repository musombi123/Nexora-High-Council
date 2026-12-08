from app.domain.reporting import build_council_brief


def test_brief_groups_reports_and_preserves_reported_not_verified_distinction():
    body = build_council_brief([
        {
            "id": 12, "seat_name": "Engine", "task_title": "Runtime smoke test",
            "outcome": "completed", "summary": "Project launched successfully.",
            "evidence_reference": "private://evidence/12", "review_status": "pending",
        },
        {
            "id": 13, "seat_name": "Engine", "task_title": "Crash reproduction",
            "outcome": "needs_attention", "summary": "Crash reproduced on startup.",
            "evidence_reference": "private://evidence/13", "review_status": "pending",
        },
    ], "2026-12-01 to 2026-12-06")

    assert "Council-reviewed reports included: 2" in body
    assert "ENGINE — 2 report(s)" in body
    assert "NEEDS ATTENTION" in body
    assert "not independently verified" in body
    assert "private://evidence/13" in body


def test_brief_rejects_empty_or_incomplete_reports():
    try:
        build_council_brief([], "cycle-1")
    except ValueError as exc:
        assert "At least one" in str(exc)
    else:
        raise AssertionError("Empty report collection must be rejected.")

    try:
        build_council_brief([{"id": 1}], "cycle-1")
    except ValueError as exc:
        assert "missing required fields" in str(exc)
    else:
        raise AssertionError("Incomplete reports must be rejected.")


def test_brief_rejects_unknown_outcome():
    report = {
        "id": 1, "seat_name": "Research", "task_title": "Verify claim",
        "outcome": "probably_true", "summary": "Claim seems right.",
        "evidence_reference": "private://evidence/1",
    }
    try:
        build_council_brief([report], "cycle-1")
    except ValueError as exc:
        assert "Unsupported report outcome" in str(exc)
    else:
        raise AssertionError("Unknown outcomes must be rejected.")
