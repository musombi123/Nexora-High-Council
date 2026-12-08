"""Deterministic preparation of Council Briefs from accepted report records.

This module formats supplied facts only. It does not infer misconduct, verify claims,
or turn an unreviewed report into a verified finding.
"""
from collections import defaultdict
from typing import Any


VALID_OUTCOMES = {"completed", "blocked", "needs_attention", "failed"}


def build_council_brief(reports: list[dict[str, Any]], period_label: str) -> str:
    if not reports:
        raise ValueError("At least one accepted report is required.")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for report in reports:
        required = ("id", "seat_name", "task_title", "outcome", "summary", "evidence_reference")
        missing = [key for key in required if not str(report.get(key, "")).strip()]
        if missing:
            raise ValueError(f"Report is missing required fields: {', '.join(missing)}")
        outcome = str(report["outcome"]).strip().lower()
        if outcome not in VALID_OUTCOMES:
            raise ValueError(f"Unsupported report outcome: {outcome}")
        grouped[str(report["seat_name"]).strip()].append({**report, "outcome": outcome})

    lines = [
        "NEXORA INTERACTIVE STUDIOS — HIGH COUNCIL BRIEF",
        f"Reporting period: {period_label}",
        f"Council-reviewed reports included: {len(reports)}",
        "",
        "STATUS KEY: Only accepted or verified reports are included. Accepted means reviewed for inclusion; verified means evidence was independently checked. Member-reported outcomes are not independently verified unless the review status explicitly says verified.",
    ]
    for seat_name in sorted(grouped, key=str.casefold):
        items = grouped[seat_name]
        lines.extend(["", f"{seat_name.upper()} — {len(items)} report(s)"])
        for item in sorted(items, key=lambda row: str(row["id"])):
            lines.extend([
                f"- Report #{item['id']} | {item['outcome'].replace('_', ' ').upper()}",
                f"  Task: {str(item['task_title']).strip()}",
                f"  Summary: {str(item['summary']).strip()}",
                f"  Evidence reference: {str(item['evidence_reference']).strip()}",
                f"  Review status: {str(item.get('review_status', 'pending')).strip()}",
            ])
    lines.extend([
        "",
        "COUNCIL ATTENTION",
        "Review blocked, failed and needs-attention items. Confirm decisions and assign follow-up actions in the Council platform.",
        "Source of truth: Nexora High Council report records. This brief is a generated summary, not a substitute for source evidence.",
    ])
    return "\n".join(lines)
