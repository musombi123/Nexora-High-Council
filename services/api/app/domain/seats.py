from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class CouncilSeat:
    number: int
    slug: str
    name: str
    requires_desktop: bool
    responsibility: str


# The six seat definitions are application-owned constants, not user-created records.
COUNCIL_SEATS: tuple[CouncilSeat, ...] = (
    CouncilSeat(1, "engine", "Engine", True, "Runtime stability, loading, crashes and exports."),
    CouncilSeat(2, "gameplay", "Gameplay", True, "Playability, controls, levels and scoring."),
    CouncilSeat(3, "art-world", "Art / World", True, "World design, maps, characters and interface quality."),
    CouncilSeat(4, "ai-npc", "AI / NPC", True, "NPC behaviour, dialogue and generated worlds."),
    CouncilSeat(5, "platform", "Platform", True, "Website, login, uploads and Movie-to-Game workflows."),
    CouncilSeat(6, "research", "Research", False, "Fact-checking, competitor research and evidence-based reports."),
)

if len(COUNCIL_SEATS) != 6 or tuple(seat.number for seat in COUNCIL_SEATS) != (1, 2, 3, 4, 5, 6):
    raise RuntimeError("Nexora High Council must define exactly six ordered seats.")


def list_seats() -> list[dict[str, object]]:
    """Return serialisable definitions; callers must not mutate the source tuple."""
    return [asdict(seat) for seat in COUNCIL_SEATS]


def applicant_can_apply_for_seat(has_desktop: bool, seat_number: int) -> bool:
    """Enforce device eligibility independently of frontend visibility."""
    seat = next((item for item in COUNCIL_SEATS if item.number == seat_number), None)
    if seat is None:
        return False
    return has_desktop or not seat.requires_desktop
