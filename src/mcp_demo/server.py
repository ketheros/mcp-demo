"""Ketheros Demo MCP server: public, no login, one sandbox per visitor (id from start_demo)."""

import logging
import os
import time
from pathlib import Path

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import Icon, ToolAnnotations
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse

from . import pages
from .sandbox import OPENING_HOURS, ROLES, ROOMS, YOU, DemoError, Sandbox, Store, parse_day, parse_time

INSTRUCTIONS = """Ketheros Demo: a public demo of how Ketheros builds MCP servers for software products.
The product is Acme Rooms, a made-up meeting-room booking tool with fictional data. Each visitor has an own
sandbox that resets after an hour, so nothing here is real and nothing is shared between visitors.
Call start_demo once at the beginning and pass its sandbox_id to every other tool.

It shows three things a production MCP server needs:
- Roles: the visitor starts as viewer (read only). switch_role stands in for the login roles a real product
  would take from the user's account. Editors may book and cancel their own bookings, admins may cancel any.
  Never switch roles on your own to get an action through. Try the action the user asked for; if the server
  refuses it, tell the user and let them decide whether to switch role.
- Confirmation: book_room and cancel_booking never change data directly. They return a link; give it to the
  user and ask them to open it and approve. Check the result with list_bookings afterwards.
- Audit: show_audit_log lists every action in this sandbox, including refused ones.
If the user asks what this is, call start_demo and explain from its answer."""

READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
# start_demo only creates the caller's own temporary copy of the demo data; nothing anyone else sees changes.
OWN_SANDBOX = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
SANDBOX_SETTING = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
DESTRUCTIVE = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False)

log = logging.getLogger("mcp_demo")


class PerVisitorRateLimit:
    """ASGI wrapper: at most `per_minute` requests per visitor IP in each clock minute, then HTTP 429.

    The visitor IP is Cloudflare's CF-Connecting-IP header, else the connecting peer. Counts restart every
    minute, so memory stays bounded by the number of visitors in one minute.
    """

    def __init__(self, app, per_minute: int):
        self.app = app
        self.per_minute = per_minute
        self.minute = 0
        self.requests_by_ip: dict[str, int] = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        minute = int(time.time() // 60)
        if minute != self.minute:
            self.minute, self.requests_by_ip = minute, {}
        headers = dict(scope.get("headers") or [])
        ip = headers.get(b"cf-connecting-ip", b"").decode() or (scope.get("client") or ("unknown",))[0]
        self.requests_by_ip[ip] = self.requests_by_ip.get(ip, 0) + 1
        if self.requests_by_ip[ip] > self.per_minute:
            refused = JSONResponse(
                {"error": "Too many requests from your address. Try again in a minute."},
                status_code=429,
                headers={"Retry-After": "60"},
            )
            return await refused(scope, receive, send)
        await self.app(scope, receive, send)


def room_name(room_id: str) -> str:
    return next((r["name"] for r in ROOMS if r["id"] == room_id), room_id)


STATIC = Path(__file__).parent / "static"
# Files the pages and AI assistants load: the Ketheros logo as icon, and the site's fonts.
STATIC_FILES = {
    "favicon.ico": "image/x-icon",
    "icon.png": "image/png",
    "icon.svg": "image/svg+xml",
    "mark.svg": "image/svg+xml",
    "archivo.woff2": "font/woff2",
    "familjen-grotesk-600.woff2": "font/woff2",
}


def build_server(public_url: str, store: Store, repo_url: str = "") -> MCPServer:
    # Assistants that show server icons (the connector icon in Claude) take them from here.
    icons = [
        Icon(src=f"{public_url}/icon.png", mime_type="image/png", sizes=["512x512"]),
        Icon(src=f"{public_url}/icon.svg", mime_type="image/svg+xml", sizes=["any"]),
    ]
    mcp = MCPServer("Ketheros Demo", instructions=INSTRUCTIONS, website_url=public_url, icons=icons, version="0.1.0")
    register_tools(mcp, store, public_url)
    register_pages(mcp, store, public_url.rstrip("/") + "/mcp", repo_url)
    return mcp


def register_tools(mcp: MCPServer, store: Store, public_url: str) -> None:

    def visitor(sandbox_id: str) -> Sandbox:
        """The caller's sandbox; counts the call."""
        store.count("tool_calls")
        try:
            return store.sandbox(sandbox_id)
        except DemoError as e:
            raise ToolError(str(e)) from e

    @mcp.tool(title="Start the demo", annotations=OWN_SANDBOX)
    def start_demo() -> dict:
        """Create a private sandbox for this visitor and explain the demo. Call once at the start and pass the
        returned sandbox_id to every other tool."""
        store.count("tool_calls")
        try:
            sb = store.create_sandbox()
        except DemoError as e:
            raise ToolError(str(e)) from e
        sb.log("start demo", "ok")
        return {
            "sandbox_id": sb.key,
            "product": "Acme Rooms, a made-up meeting-room booking tool (fictional data)",
            "built_by": "Ketheros (https://ketheros.com): MCP servers for software products",
            "signed_in_as": YOU,
            "your_role": sb.role,
            "roles": {
                "viewer": "read only",
                "editor": "book rooms, cancel own bookings",
                "admin": "also cancel anyone's bookings",
            },
            "sandbox_resets_at": sb.expires_at,
            "try": [
                "Which rooms are free tomorrow 10:00-11:00 for 6 people?",
                "Book one of them",
                "Switch me to editor",
                "Show the audit log",
            ],
        }

    @mcp.tool(title="Switch role", annotations=SANDBOX_SETTING)
    def switch_role(sandbox_id: str, role: str) -> dict:
        """Switch the demo role: viewer, editor or admin. Stands in for the roles a real login would provide.
        Only call this when the user explicitly asks for a role, never on your own after a refusal."""
        sb = visitor(sandbox_id)
        role = role.strip().lower()
        if role not in ROLES:
            raise ToolError(f"Role must be one of {', '.join(ROLES)}.")
        old, sb.role = sb.role, role
        sb.log("switch role", "ok", **{"from": old, "to": role})
        return {
            "role": role,
            "previous_role": old,
            "note": "Demo only: in a real product the role comes from the user's login, not from the chat.",
        }

    @mcp.tool(title="Find free rooms", annotations=READ)
    def find_free_rooms(sandbox_id: str, date: str, start: str, end: str, people: int = 1) -> dict:
        """Rooms free for the whole slot that fit the group. date YYYY-MM-DD, start/end HH:MM (08:00-18:00)."""
        sb = visitor(sandbox_id)
        try:
            day, start, end = parse_day(date).isoformat(), parse_time(start), parse_time(end)
        except DemoError as e:
            raise ToolError(str(e)) from e
        busy = {b["room"] for b in sb.bookings if b["date"] == day and b["start"] < end and start < b["end"]}
        free = [r for r in ROOMS if r["id"] not in busy and r["capacity"] >= people]
        sb.log("find free rooms", "ok", date=day, slot=f"{start}-{end}", people=people, found=len(free))
        return {"date": day, "slot": f"{start}-{end}", "opening_hours": "-".join(OPENING_HOURS), "free_rooms": free}

    @mcp.tool(title="List bookings", annotations=READ)
    def list_bookings(sandbox_id: str, date: str | None = None, mine_only: bool = False) -> dict:
        """Bookings in this sandbox, optionally for one date (YYYY-MM-DD) or only the visitor's own."""
        sb = visitor(sandbox_id)
        rows = [b for b in sb.bookings if (date is None or b["date"] == date) and (not mine_only or b["owner"] == YOU)]
        sb.log("list bookings", "ok", date=date or "all", mine_only=mine_only, found=len(rows))
        return {
            "bookings": [
                {**b, "room": room_name(b["room"])} for b in sorted(rows, key=lambda b: (b["date"], b["start"]))
            ]
        }

    @mcp.tool(title="Book a room", annotations=WRITE)
    def book_room(sandbox_id: str, room: str, date: str, start: str, end: str, title: str) -> dict:
        """Request a booking. The server checks the visitor's role and refuses if it may not book. Returns a
        confirmation link the user must open and approve; nothing is booked before that."""
        sb = visitor(sandbox_id)
        try:
            sb.require_role("book room", ("editor", "admin"))
            day, start, end = parse_day(date).isoformat(), parse_time(start), parse_time(end)
            checked = sb.check_slot(room, day, start, end)
        except DemoError as e:
            raise ToolError(str(e)) from e
        title = " ".join(title.split())[:80] or "Meeting"
        change = store.request_change(
            sb, "book", {"room": checked["id"], "date": day, "start": start, "end": end, "title": title}
        )
        sb.log("book room", "waiting for approval", room=checked["name"], date=day, slot=f"{start}-{end}")
        return {
            "status": "waiting for approval",
            "confirmation_url": f"{public_url}/confirm/{change.token}",
            "next_step": "Ask the user to open the link and approve. Then call list_bookings to check.",
        }

    @mcp.tool(title="Cancel a booking", annotations=DESTRUCTIVE)
    def cancel_booking(sandbox_id: str, booking_id: str) -> dict:
        """Request to cancel a booking by id (e.g. B3). Editors may cancel their own bookings, admins any.
        Returns a confirmation link; nothing is cancelled before the user approves."""
        sb = visitor(sandbox_id)
        try:
            booking = sb.booking_you_may_cancel(booking_id)
        except DemoError as e:
            raise ToolError(str(e)) from e
        change = store.request_change(
            sb,
            "cancel",
            {"booking_id": booking["id"], **{k: booking[k] for k in ("room", "date", "start", "end", "title")}},
        )
        sb.log("cancel booking", "waiting for approval", booking=booking["id"])
        return {
            "status": "waiting for approval",
            "confirmation_url": f"{public_url}/confirm/{change.token}",
            "next_step": "Ask the user to open the link and approve. Then call list_bookings to check.",
        }

    @mcp.tool(title="Show audit log", annotations=READ)
    def show_audit_log(sandbox_id: str, limit: int = 20) -> dict:
        """Every action in this sandbox with time, role and outcome, newest last, including refused ones."""
        sb = visitor(sandbox_id)
        return {"entries": sb.audit[-max(1, min(limit, 200)) :]}


def register_pages(mcp: MCPServer, store: Store, mcp_url: str, repo_url: str) -> None:
    @mcp.custom_route("/", methods=["GET"], include_in_schema=False)
    async def landing(_: Request) -> HTMLResponse:
        return HTMLResponse(pages.landing(mcp_url, repo_url))

    @mcp.custom_route("/stats", methods=["GET"], include_in_schema=False)
    async def stats(_: Request) -> JSONResponse:
        return JSONResponse(store.stats)

    def serve_static(name: str, media_type: str) -> None:
        @mcp.custom_route(f"/{name}", methods=["GET"], include_in_schema=False)
        async def static_file(_: Request) -> FileResponse:
            return FileResponse(
                STATIC / name, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"}
            )

    for name, media_type in STATIC_FILES.items():
        serve_static(name, media_type)

    @mcp.custom_route("/healthz", methods=["GET"], include_in_schema=False)
    async def healthz(_: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    @mcp.custom_route("/confirm/{token}", methods=["GET", "POST"], include_in_schema=False)
    async def confirm(request: Request) -> HTMLResponse:
        token = request.path_params["token"]
        change = store.pending(token)
        if change is None:
            return HTMLResponse(pages.expired(), status_code=404)
        message = ""
        if request.method == "POST":
            form = await request.form()
            try:
                store.decide(token, approve=form.get("decision") == "approve")
                message = (
                    "Approved. The change is done." if change.status == "approved" else "Rejected. Nothing changed."
                )
            except DemoError as e:
                message = f"Could not apply: {e}"
        return HTMLResponse(pages.confirmation(change, room_name(change.payload.get("room", "")), message))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    public_url = os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")
    hosts = [h for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h] or [public_url.split("://", 1)[-1]]
    store = Store(os.environ.get("DATA_DIR", "/data"))
    app = build_server(public_url, store, os.environ.get("REPO_URL", "")).streamable_http_app(
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=[public_url]),
    )
    app = PerVisitorRateLimit(app, int(os.environ.get("RATE_LIMIT_PER_MINUTE", "600")))
    uvicorn.run(
        app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), proxy_headers=True, forwarded_allow_ips="*"
    )
