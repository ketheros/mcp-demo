"""End to end: the real server on a local port, real MCP clients, the confirmation page over HTTP."""

import asyncio
import json
import re
import socket
import threading
import time
from datetime import date, timedelta

import httpx
import pytest
import uvicorn
from mcp import Client
from mcp.server.transport_security import TransportSecuritySettings

from mcp_demo.sandbox import Store
from mcp_demo.server import PerVisitorRateLimit, build_server

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    store = Store(str(tmp_path_factory.mktemp("data")))
    app = build_server(url, store).streamable_http_app(
        json_response=True, transport_security=TransportSecuritySettings(allowed_hosts=[f"127.0.0.1:{port}"])
    )
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield url, store
    srv.should_exit = True


def data(result):
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


async def call(client, tool, **args):
    return await client.call_tool(tool, args)


async def start(client):
    return data(await call(client, "start_demo"))["sandbox_id"]


def test_full_flow_with_roles_confirmation_and_audit(server):
    url, store = server

    async def flow():
        async with Client(url + "/mcp") as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert tools["find_free_rooms"].annotations.read_only_hint is True
            assert tools["cancel_booking"].annotations.destructive_hint is True
            assert tools["start_demo"].annotations.read_only_hint is True
            assert tools["switch_role"].annotations.read_only_hint is False

            sid = await start(client)
            free = data(
                await call(
                    client, "find_free_rooms", sandbox_id=sid, date=TOMORROW, start="13:00", end="14:00", people=6
                )
            )
            assert "Spree" not in [r["name"] for r in free["free_rooms"]]  # seeded hiring interview
            assert "Havel" in [r["name"] for r in free["free_rooms"]]

            refused = await call(
                client,
                "book_room",
                sandbox_id=sid,
                room="Havel",
                date=TOMORROW,
                start="13:00",
                end="14:00",
                title="Demo",
            )
            assert refused.is_error and "Permission denied" in refused.content[0].text

            assert "Demo only" in data(await call(client, "switch_role", sandbox_id=sid, role="editor"))["note"]
            pending = data(
                await call(
                    client,
                    "book_room",
                    sandbox_id=sid,
                    room="Havel",
                    date=TOMORROW,
                    start="13:00",
                    end="14:00",
                    title="<script>x</script> Demo",
                )
            )
            assert pending["status"] == "waiting for approval"
            mine = data(await call(client, "list_bookings", sandbox_id=sid, mine_only=True))
            assert mine["bookings"] == []  # nothing booked before approval

            async with httpx.AsyncClient() as http:
                page = await http.get(pending["confirmation_url"])
                assert page.status_code == 200 and "<script>x" not in page.text and "&lt;script&gt;" in page.text
                assert "Jana Weber (editor)" in page.text
                assert re.search(r"<dd>\d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} UTC</dd>", page.text)
                done = await http.post(pending["confirmation_url"], data={"decision": "approve"})
                assert "Approved" in done.text

            mine = data(await call(client, "list_bookings", sandbox_id=sid, mine_only=True))
            assert [b["room"] for b in mine["bookings"]] == ["Havel"]

            others = data(await call(client, "list_bookings", sandbox_id=sid, date=TOMORROW))["bookings"]
            someone_else = next(b for b in others if b["owner"] != mine["bookings"][0]["owner"])
            refused = await call(client, "cancel_booking", sandbox_id=sid, booking_id=someone_else["id"])
            assert refused.is_error and "admin" in refused.content[0].text

            audit = data(await call(client, "show_audit_log", sandbox_id=sid, limit=50))["entries"]
            outcomes = [e["outcome"] for e in audit]
            assert outcomes.count("denied") == 2 and "approved via link" in outcomes
            assert {e["who"] for e in audit} == {"Jana Weber"}
            booking_steps = [e["outcome"] for e in audit if e["action"] == "book room"]
            assert booking_steps == ["denied", "waiting for approval", "approved via link"]

    asyncio.run(flow())
    assert store.stats["changes_approved"] >= 1 and store.stats["tool_calls"] >= 9


def test_each_session_gets_its_own_sandbox(server):
    url, store = server

    async def two_visitors():
        async with Client(url + "/mcp") as a, Client(url + "/mcp") as b:
            sid_a, sid_b = await start(a), await start(b)
            data(await call(a, "switch_role", sandbox_id=sid_a, role="admin"))
            audit_a = data(await call(a, "show_audit_log", sandbox_id=sid_a))["entries"]
            audit_b = data(await call(b, "show_audit_log", sandbox_id=sid_b))["entries"]
            expired = await call(b, "list_bookings", sandbox_id="acme-made-up")
            assert expired.is_error and "start_demo" in expired.content[0].text
            return audit_a[-1]["role"], audit_b[-1]["role"]

    assert asyncio.run(two_visitors()) == ("admin", "viewer")


def test_landing_and_stats_pages(server):
    url, _ = server
    page = httpx.get(url + "/")
    assert page.status_code == 200 and url + "/mcp" in page.text
    assert "sessions started" not in page.text and "Demo only" in page.text
    assert httpx.get(url + "/stats").json()["sessions_started"] >= 1
    assert httpx.get(url + "/confirm/not-a-token").status_code == 404


def test_logo_is_served_and_announced_as_server_icon(server):
    url, _ = server
    for path, kind in [("/favicon.ico", "image/x-icon"), ("/icon.png", "image/png"), ("/icon.svg", "image/svg+xml")]:
        r = httpx.get(url + path)
        assert r.status_code == 200 and r.headers["content-type"].startswith(kind) and r.content

    async def server_icons(mode):
        async with Client(url + "/mcp", mode=mode) as client:
            return [i.src for i in client.server_info.icons]

    for mode in ("legacy", "auto"):
        assert asyncio.run(server_icons(mode)) == [url + "/icon.png", url + "/icon.svg"], mode


def test_rate_limit_refuses_one_visitor_and_not_the_next(tmp_path):
    app = build_server("http://demo.test", Store(str(tmp_path))).streamable_http_app(json_response=True)
    limited = PerVisitorRateLimit(app, per_minute=3)

    async def hits():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=limited), base_url="http://demo.test") as c:
            first = [
                (await c.get("/healthz", headers={"CF-Connecting-IP": "203.0.113.1"})).status_code for _ in range(4)
            ]
            other = (await c.get("/healthz", headers={"CF-Connecting-IP": "203.0.113.2"})).status_code
            return first, other

    first, other = asyncio.run(hits())
    assert first == [200, 200, 200, 429]
    assert other == 200


def test_parallel_tool_calls_count_without_crashing(tmp_path):
    # Claude.ai calls tools in parallel; each call saves the counters to disk.
    store = Store(str(tmp_path))
    errors = []

    def count_many():
        try:
            for _ in range(200):
                store.count("tool_calls")
        except Exception as e:  # noqa: BLE001 - any crash is the failure we look for
            errors.append(e)

    threads = [threading.Thread(target=count_many) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert json.loads((tmp_path / "stats.json").read_text())["tool_calls"] == 1600
