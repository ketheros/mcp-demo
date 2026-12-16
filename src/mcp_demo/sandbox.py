"""The made-up product behind the demo: Acme Rooms, a meeting-room booking tool.

Every visitor gets an own copy of the data (a sandbox). Its id is returned by start_demo and passed to
every tool, because MCP 2026-07-28 has no connection or session identity a server could key on.
Writes never apply directly: they create a pending change that a person approves
on a confirmation page. Everything a visitor does lands in the sandbox's audit log.
"""

import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SANDBOX_TTL_SECONDS = 3600
MAX_SANDBOXES = 5000
ROLES = ("viewer", "editor", "admin")
OPENING_HOURS = ("08:00", "18:00")

ROOMS = [
    {"id": "R1", "name": "Elbe", "capacity": 4, "floor": 1, "equipment": ["screen"]},
    {"id": "R2", "name": "Spree", "capacity": 6, "floor": 1, "equipment": ["screen", "whiteboard"]},
    {"id": "R3", "name": "Havel", "capacity": 10, "floor": 2, "equipment": ["screen", "video call", "whiteboard"]},
    {"id": "R4", "name": "Mosel", "capacity": 2, "floor": 2, "equipment": []},
    {"id": "R5", "name": "Rhein", "capacity": 16, "floor": 3, "equipment": ["projector", "video call"]},
]

# (room, day offset, start, end, title, owner): fictional colleagues, so the visitor's own bookings stand out.
SEED_BOOKINGS = [
    ("R2", 0, "09:00", "10:00", "Sales stand-up", "Mia Becker"),
    ("R3", 0, "10:00", "11:30", "Customer onboarding: Example Corp", "Jonas Wolf"),
    ("R5", 0, "14:00", "16:00", "All hands", "Lea Schmidt"),
    ("R1", 0, "15:00", "15:30", "1:1", "Paul Fischer"),
    ("R3", 1, "09:30", "10:30", "Product review", "Lea Schmidt"),
    ("R2", 1, "13:00", "14:00", "Hiring interview", "Mia Becker"),
    ("R4", 1, "11:00", "11:30", "Phone call", "Jonas Wolf"),
    ("R5", 2, "10:00", "12:00", "Quarterly planning", "Paul Fischer"),
]

# The demo visitor is signed in as this fictional person (matches the website mock-up).
YOU = "Jana Weber"


# One name per action in the audit log, the same for refusal, request and approval.
ACTION_NAMES = {"book": "book room", "cancel": "cancel booking"}


class DemoError(Exception):
    """A request the demo refuses; the message is shown to the visitor."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise DemoError(f"Date must look like 2026-12-10, got {value!r}.") from e


def parse_time(value: str) -> str:
    try:
        return datetime.strptime(value, "%H:%M").strftime("%H:%M")
    except ValueError as e:
        raise DemoError(f"Time must look like 14:30, got {value!r}.") from e


@dataclass
class Sandbox:
    key: str
    created: float = field(default_factory=time.time)
    role: str = "viewer"
    bookings: list[dict] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)
    next_booking: int = 1

    def __post_init__(self) -> None:
        today = date.today()
        for room, offset, start, end, title, owner in SEED_BOOKINGS:
            self.add_booking(room, (today + timedelta(days=offset)).isoformat(), start, end, title, owner)

    @property
    def expires_at(self) -> str:
        return datetime.fromtimestamp(self.created + SANDBOX_TTL_SECONDS, timezone.utc).strftime("%H:%M UTC")

    def log(self, action: str, outcome: str, **details) -> None:
        self.audit.append(
            {"time": _now(), "who": YOU, "role": self.role, "action": action, "outcome": outcome, **details}
        )

    def add_booking(self, room: str, day: str, start: str, end: str, title: str, owner: str) -> dict:
        booking = {
            "id": f"B{self.next_booking}",
            "room": room,
            "date": day,
            "start": start,
            "end": end,
            "title": title,
            "owner": owner,
        }
        self.next_booking += 1
        self.bookings.append(booking)
        return booking

    def require_role(self, action: str, allowed: tuple[str, ...], note: str = "") -> None:
        if self.role not in allowed:
            self.log(action, "denied", reason=f"role {self.role} may not do this{note}")
            raise DemoError(
                f"Permission denied: '{action}' needs the role {' or '.join(allowed)}{note}, and you are '{self.role}'. "
                "Tell the user; switch roles only if they ask you to."
            )

    def booking_you_may_cancel(self, booking_id: str) -> dict:
        """The booking, if the current role may cancel it: editors their own, admins any."""
        booking = next((b for b in self.bookings if b["id"].lower() == booking_id.strip().lower()), None)
        if booking is None:
            raise DemoError(f"No booking {booking_id!r} in this sandbox. Use list_bookings to see the ids.")
        self.require_role("cancel booking", ("editor", "admin"))
        if booking["owner"] != YOU:
            self.require_role("cancel booking", ("admin",), note=" for someone else's booking")
        return booking

    def check_slot(self, room_id: str, day: str, start: str, end: str) -> dict:
        room = next((r for r in ROOMS if r["id"] == room_id.upper() or r["name"].lower() == room_id.lower()), None)
        if room is None:
            raise DemoError(f"Unknown room {room_id!r}. Rooms: {', '.join(r['name'] for r in ROOMS)}.")
        parse_day(day)
        if not (OPENING_HOURS[0] <= start < end <= OPENING_HOURS[1]):
            raise DemoError(
                f"Bookings run between {OPENING_HOURS[0]} and {OPENING_HOURS[1]} and must end after they start."
            )
        clash = next(
            (
                b
                for b in self.bookings
                if b["room"] == room["id"] and b["date"] == day and b["start"] < end and start < b["end"]
            ),
            None,
        )
        if clash:
            raise DemoError(f"{room['name']} is already booked {clash['start']}-{clash['end']} ({clash['title']}).")
        return room


@dataclass
class PendingChange:
    token: str
    sandbox_key: str
    kind: str  # "book" or "cancel"
    payload: dict
    requested_by_role: str
    requested_at: str = field(default_factory=_now)
    status: str = "pending"  # pending, approved, rejected, failed


class Store:
    """All sandboxes and pending changes in memory, plus the public usage counters on disk."""

    def __init__(self, data_dir: str | None = None):
        self._lock = threading.Lock()
        self._stats_lock = threading.Lock()
        self._sandboxes: dict[str, Sandbox] = {}
        self._pending: dict[str, PendingChange] = {}
        self._stats_file = Path(data_dir) / "stats.json" if data_dir else None
        self.stats = {"sessions_started": 0, "tool_calls": 0, "changes_approved": 0, "since": _now()[:10]}
        if self._stats_file and self._stats_file.exists():
            self.stats.update(json.loads(self._stats_file.read_text()))

    def count(self, counter: str) -> None:
        # Own lock: tools run in parallel threads, and count() is also called while _lock is held.
        with self._stats_lock:
            self.stats[counter] += 1
            if self._stats_file:
                self._stats_file.parent.mkdir(parents=True, exist_ok=True)
                tmp = self._stats_file.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.stats))
                tmp.replace(self._stats_file)

    def _drop_expired(self) -> None:
        cutoff = time.time() - SANDBOX_TTL_SECONDS
        for old in [k for k, s in self._sandboxes.items() if s.created < cutoff]:
            del self._sandboxes[old]
        self._pending = {t: p for t, p in self._pending.items() if p.sandbox_key in self._sandboxes}

    def create_sandbox(self) -> Sandbox:
        with self._lock:
            self._drop_expired()
            if len(self._sandboxes) >= MAX_SANDBOXES:
                raise DemoError("The demo is full right now. Please try again in a few minutes.")
            sandbox = Sandbox("acme-" + secrets.token_urlsafe(9))
            self._sandboxes[sandbox.key] = sandbox
        self.count("sessions_started")
        return sandbox

    def sandbox(self, key: str) -> Sandbox:
        with self._lock:
            self._drop_expired()
            sandbox = self._sandboxes.get(key.strip())
        if sandbox is None:
            raise DemoError(
                "Unknown or expired sandbox_id. Call start_demo to get a fresh sandbox; "
                "sandboxes reset after an hour."
            )
        return sandbox

    def request_change(self, sandbox: Sandbox, kind: str, payload: dict) -> PendingChange:
        change = PendingChange(secrets.token_urlsafe(16), sandbox.key, kind, payload, sandbox.role)
        with self._lock:
            self._pending[change.token] = change
        return change

    def pending(self, token: str) -> PendingChange | None:
        change = self._pending.get(token)
        if change and change.sandbox_key not in self._sandboxes:
            return None
        return change

    def decide(self, token: str, approve: bool) -> PendingChange:
        """Apply or reject a pending change. Raises DemoError when it no longer applies."""
        change = self.pending(token)
        if change is None:
            raise DemoError("This link has expired. Demo sandboxes reset after an hour.")
        if change.status != "pending":
            return change
        sandbox = self._sandboxes[change.sandbox_key]
        p = change.payload
        if not approve:
            change.status = "rejected"
            sandbox.log(ACTION_NAMES[change.kind], "rejected via link", token=token[:6])
            return change
        try:
            if change.kind == "book":
                sandbox.check_slot(p["room"], p["date"], p["start"], p["end"])
                booking = sandbox.add_booking(p["room"], p["date"], p["start"], p["end"], p["title"], YOU)
                p["booking_id"] = booking["id"]
            else:
                if not any(b["id"] == p["booking_id"] for b in sandbox.bookings):
                    raise DemoError(f"Booking {p['booking_id']} no longer exists.")
                sandbox.bookings = [b for b in sandbox.bookings if b["id"] != p["booking_id"]]
        except DemoError as e:
            change.status = "failed"
            sandbox.log(ACTION_NAMES[change.kind], "failed on approval", reason=str(e))
            raise
        change.status = "approved"
        sandbox.log(ACTION_NAMES[change.kind], "approved via link", **{k: v for k, v in p.items() if k != "title"})
        self.count("changes_approved")
        return change
