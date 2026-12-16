"""HTML for the two pages people see in a browser: the landing page and the confirmation page."""

from datetime import datetime
from html import escape

from .sandbox import YOU

STYLE = """
:root { --paper:#f8f7f3; --card:#fff; --ink:#1c1f26; --soft:#5b5f6b; --line:#e4e1d8; --gold:#9a7420;
  --gold-fill:#b68f40; --gold-soft:#f6eedb; --good:#24704a; --bad:#a3332a; color-scheme: light; }
@media (prefers-color-scheme: dark) { :root { color-scheme: dark; --paper:#15171c; --card:#1c1f26; --ink:#f1f0ea;
  --soft:#a9adb8; --line:#2c303a; --gold:#e0b638; --gold-fill:#b58f1c; --gold-soft:#2e2716;
  --good:#6fcf9c; --bad:#f08a80; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:18px/1.55 "Segoe UI", system-ui, sans-serif; }
main { max-width: 760px; margin: 0 auto; padding: 48px max(20px, env(safe-area-inset-left, 0px));
  display:flex; flex-direction:column; gap:22px; }
.brand { font: 600 .8rem ui-monospace, Menlo, monospace; letter-spacing:.12em; text-transform:uppercase;
  color:var(--gold); }
h1 { font-size: clamp(2rem, 6vw, 2.8rem); line-height:1.1; margin:0; letter-spacing:-.02em; }
h2 { font-size: 1.25rem; margin: 0; }
p { margin: 0; }
.soft { color: var(--soft); }
.card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:20px 22px;
  display:flex; flex-direction:column; gap:10px; }
code, .mono { font-family: ui-monospace, Menlo, monospace; font-size: .9em; }
.url { background: var(--gold-soft); padding: 10px 14px; border-radius: 10px; overflow-x:auto; white-space:nowrap; }
dl { display:grid; grid-template-columns: 9em 1fr; gap:6px 14px; margin:0; }
dt { color: var(--soft); } dd { margin:0; overflow-wrap:anywhere; }
.stats { display:flex; flex-wrap:wrap; gap:28px; }
.stats b { display:block; font-size:2rem; color:var(--gold); font-variant-numeric: tabular-nums; }
.actions { display:flex; gap:12px; flex-wrap:wrap; }
button { font: inherit; padding: 10px 22px; border-radius: 10px; border: 1px solid var(--line); cursor:pointer;
  background: var(--card); color: var(--ink); }
button.approve { background: var(--gold-fill); border-color: var(--gold-fill); color: #fff; font-weight: 600; }
button:focus-visible { outline: 3px solid var(--gold); outline-offset: 2px; }
.ok { color: var(--good); font-weight: 600; } .no { color: var(--bad); font-weight: 600; }
ul { margin: 0; padding-left: 1.2em; }
"""


def layout(title: str, body: str) -> str:
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head>"
        f'<body><main><div class="brand">Ketheros Demo</div>{body}</main></body></html>'
    )


def landing(mcp_url: str, stats: dict, repo_url: str) -> str:
    repo = f'<p>Source code: <a href="{escape(repo_url)}">{escape(repo_url)}</a> (MIT).</p>' if repo_url else ""
    return layout(
        "Ketheros Demo MCP Server",
        f"""
<h1>Try a production-style MCP server in one minute.</h1>
<p class="soft">Ketheros builds MCP servers that make software products usable from ChatGPT and Claude, with roles,
confirmation for every change, and an audit log. This demo runs the same pattern on a made-up room booking tool,
Acme Rooms. No account, no real data: every visitor gets an own copy that resets after an hour.</p>
<div class="card">
  <h2>Add it to your AI assistant</h2>
  <div class="url mono">{escape(mcp_url)}</div>
  <ul>
    <li><b>Claude:</b> Settings, Connectors, Add custom connector, paste the URL.</li>
    <li><b>ChatGPT:</b> Settings, Apps, Developer mode, Create app, paste the URL, no authentication.</li>
    <li><b>Claude Code:</b> <code>claude mcp add --transport http ketheros-demo {escape(mcp_url)}</code></li>
  </ul>
</div>
<div class="card">
  <h2>Things to ask</h2>
  <ul>
    <li>"Which rooms are free tomorrow from 10 to 11 for 6 people?"</li>
    <li>"Book Spree for that slot." (you start as a viewer, so this is refused)</li>
    <li>"Switch me to editor and book it again." Then open the link and approve.</li>
    <li>"Show me the audit log."</li>
  </ul>
</div>
<div class="card">
  <h2>Usage since {escape(str(stats.get("since", "")))}</h2>
  <div class="stats">
    <div><b>{stats.get("sessions_started", 0)}</b>sessions started</div>
    <div><b>{stats.get("tool_calls", 0)}</b>tool calls</div>
    <div><b>{stats.get("changes_approved", 0)}</b>changes approved</div>
  </div>
</div>
{repo}
<p class="soft">Want this for your product? <a href="https://ketheros.com">ketheros.com</a></p>
""",
    )


def confirmation(change, room_name: str, done_message: str = "") -> str:
    p = change.payload
    if change.kind == "book":
        what = "Book a room"
        rows = [("Room", room_name), ("Date", p["date"]), ("Time", f'{p["start"]}-{p["end"]}'), ("Title", p["title"])]
    else:
        what = "Cancel a booking"
        rows = [
            ("Booking", p["booking_id"]),
            ("Room", room_name),
            ("Date", p.get("date", "")),
            ("Time", f'{p.get("start", "")}-{p.get("end", "")}'),
            ("Title", p.get("title", "")),
        ]
    requested_at = datetime.fromisoformat(change.requested_at.replace("Z", "+00:00")).strftime("%-d %b %Y, %H:%M UTC")
    rows += [("Requested by", f"{YOU} ({change.requested_by_role})"), ("Requested at", requested_at)]
    details = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in rows)
    if change.status == "pending":
        footer = """<form method="post" class="actions">
  <button class="approve" name="decision" value="approve" id="approve">Approve</button>
  <button name="decision" value="reject" id="reject">Reject</button>
</form>
<p class="soft">Nothing changes until you approve. Your assistant can see the result afterwards.</p>"""
    else:
        css = "ok" if change.status == "approved" else "no"
        footer = (
            f'<p class="{css}">{escape(done_message or change.status.capitalize())}</p>'
            '<p class="soft">You can close this tab and go back to your assistant.</p>'
        )
    return layout(
        "Confirm change: Ketheros Demo",
        f"""
<h1>Confirm: {escape(what)}</h1>
<p class="soft">Your AI assistant asked to make this change in Acme Rooms. In a real product this page sits behind
your normal login, so only you can approve it.</p>
<div class="card"><dl>{details}</dl></div>
{footer}
""",
    )


def expired() -> str:
    return layout(
        "Link expired: Ketheros Demo",
        """
<h1>This link has expired.</h1>
<p class="soft">Demo sandboxes reset after an hour. Ask your assistant to make the change again.</p>""",
    )
