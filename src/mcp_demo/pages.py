"""HTML for the two pages people see in a browser: the landing page and the confirmation page."""

from datetime import datetime
from html import escape

from .sandbox import YOU

SITE = "https://ketheros.com"

# Same look as ketheros.com: paper white, ink, brand gold #B58F1C, Archivo, square corners, light only.
STYLE = """
@font-face { font-family: Archivo; src: url(/archivo.woff2) format("woff2"); font-weight: 100 900; font-display: swap; }
@font-face { font-family: "Familjen Grotesk"; src: url(/familjen-grotesk-600.woff2) format("woff2"); font-weight: 600;
  font-display: swap; }
:root { --paper:#fbfaf8; --card:#fff; --ink:#161a1f; --soft:#59606b; --line:#c8ccd2; --gold:#b58f1c;
  --gold-ink:#846815; --gold-soft:#f5eedb; --good:#24704a; --bad:#a3332a; color-scheme: light; }
* { box-sizing: border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:18px/1.55 Archivo, system-ui, sans-serif; }
a { color: var(--ink); text-decoration-color: var(--gold); text-underline-offset: 3px; }
header { max-width: 72rem; margin: 0 auto; padding: 14px 28px; display:flex; align-items:center;
  justify-content:space-between; gap:16px; }
.logo { display:inline-flex; flex-direction:column; align-items:center; gap:6px; text-decoration:none; }
.logo img { height: 46px; width:auto; }
.logo span { font: 600 13px "Familjen Grotesk", Archivo, sans-serif; font-weight: 900; letter-spacing:.1em; }
.back { font-weight:600; font-size:.9rem; letter-spacing:1.5px; text-transform:uppercase; padding:10px 18px;
  border:1px solid var(--ink); text-decoration:none; }
.back:hover { background: var(--ink); color: var(--paper); }
main { max-width: 760px; margin: 0 auto; padding: 32px 28px 72px; display:flex; flex-direction:column; gap:22px; }
.label { font: 600 .75rem ui-monospace, Menlo, monospace; letter-spacing:.12em; text-transform:uppercase;
  color:var(--gold-ink); }
h1, h2 { font-weight: 560; letter-spacing: -.028em; line-height: 1.04; color: rgb(22 26 31 / .85);
  text-wrap: balance; margin: 0; }
h1 { font-size: clamp(2.2rem, 6vw, 3.2rem); }
h2 { font-size: 1.35rem; letter-spacing: -.015em; }
p { margin: 0; }
.soft { color: var(--soft); }
.card { background:var(--card); border:1px solid var(--line); padding:22px 24px;
  display:flex; flex-direction:column; gap:12px; }
code, .mono { font-family: ui-monospace, Menlo, monospace; font-size: .88em; }
.url { background: var(--gold-soft); padding: 10px 14px; overflow-x:auto; white-space:nowrap; }
.tag { font-size:.75rem; font-weight:600; letter-spacing:1px; text-transform:uppercase; background:var(--gold);
  color:#fff; padding:2px 8px; margin-left:6px; vertical-align: 2px; }
.note { border-left: 3px solid var(--gold); padding: 4px 0 4px 14px; color: var(--soft); font-size: .95rem; }
dl { display:grid; grid-template-columns: 9em 1fr; gap:6px 14px; margin:0; }
dt { color: var(--soft); } dd { margin:0; overflow-wrap:anywhere; }
.actions { display:flex; gap:12px; flex-wrap:wrap; align-items:center; }
button, .cta { font: inherit; font-weight:600; padding: 12px 24px; border: 1px solid var(--ink); cursor:pointer;
  background: var(--card); color: var(--ink); text-decoration:none; }
button.approve, .cta { background: var(--gold); border-color: var(--gold); color: #fff; }
button:hover, .cta:hover { filter: brightness(1.08); }
button:focus-visible, a:focus-visible { outline: 3px solid var(--gold); outline-offset: 2px; }
.ok { color: var(--good); font-weight: 600; } .no { color: var(--bad); font-weight: 600; }
ul { margin: 0; padding-left: 1.2em; display:flex; flex-direction:column; gap:6px; }
li::marker { color: var(--gold); }
@media (max-width: 560px) { .back { padding: 8px 12px; font-size: .78rem; } dl { grid-template-columns: 1fr; }
  dt { margin-top: 6px; } }
"""


def layout(title: str, body: str) -> str:
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
        f'<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/icon.svg" type="image/svg+xml">'
        f'<link rel="apple-touch-icon" href="/icon.png">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body>"
        f'<header><a class="logo" href="{SITE}" aria-label="Ketheros home"><img src="/mark.svg" alt="">'
        f'<span>KETHEROS</span></a><a class="back" href="{SITE}">&larr; Back to ketheros.com</a></header>'
        f'<main><div class="label">Ketheros Demo</div>{body}</main></body></html>'
    )


def landing(mcp_url: str, repo_url: str) -> str:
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
    <li><b>Claude</b><span class="tag">Easiest</span><br>Settings, Connectors, Add custom connector, paste the URL.</li>
    <li><b>ChatGPT</b><br>Needs ChatGPT's Developer mode, a setting for custom apps that is not available on every
      plan. Then Settings, Apps, Developer mode, Create app, paste the URL, no authentication.</li>
    <li><b>Claude Code</b><br><code>claude mcp add --transport http ketheros-demo {escape(mcp_url)}</code></li>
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
  <p class="note">Demo only: here you switch roles in the chat. In a real product your role comes from your login,
  and the assistant cannot change it.</p>
</div>
{repo}
<div class="actions"><a class="cta" href="{SITE}">Want this for your product? &rarr;</a></div>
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
