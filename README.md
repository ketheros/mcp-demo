# Ketheros Demo

A public MCP server you can add to Claude or ChatGPT and try in a minute, without an account.
It runs the pattern [Ketheros](https://ketheros.com) uses for production MCP servers on a made-up
room booking product, Acme Rooms:

- **Intent tools**, not an API mirror: "find free rooms for 6 people tomorrow at 10".
- **Roles**: visitors start as viewer; writes are refused until they switch to editor or admin.
  In a real product the role comes from the user's own login.
- **Confirmation for every change**: `book_room` and `cancel_booking` return a link. Nothing changes
  until a person opens it and approves.
- **Audit log** of every call, including refused ones.

Every visitor gets an own sandbox that resets after an hour. No real data, nothing shared.

## Try it

URL: `https://mcpdemo.ketheros.com/mcp` (Streamable HTTP, no authentication)

- **Claude**: Settings → Connectors → Add custom connector → paste the URL.
- **ChatGPT**: Settings → Apps → Developer mode → Create app → paste the URL, no authentication.
- **Claude Code**:

```bash
claude mcp add --transport http ketheros-demo https://mcpdemo.ketheros.com/mcp
```

Then ask: "Which rooms are free tomorrow from 10 to 11 for 6 people?", "Book one",
"Switch me to editor and book it again", "Show me the audit log".

## Tools

| Tool | Does | Safety label |
|---|---|---|
| `start_demo` | creates your sandbox, returns its id | write (sandbox only) |
| `switch_role` | viewer, editor or admin | write (sandbox only) |
| `find_free_rooms` | free rooms for a slot and group size | read-only |
| `list_bookings` | bookings by date, or only yours | read-only |
| `book_room` | requests a booking, returns a confirmation link | write |
| `cancel_booking` | requests a cancellation, returns a confirmation link | destructive |
| `show_audit_log` | every action in your sandbox | read-only |

Why a `sandbox_id` argument: MCP protocol version 2026-07-28 has no session, and with no login
the server cannot tell visitors apart. `start_demo` hands out a random id that the assistant
passes along. A production server takes the identity from the OAuth login instead.

## Run it

```bash
make install
make test
make start-local   # http://localhost:8000, MCP at /mcp
```

Docker: `make deploy` builds and starts the container (see `docker-compose.yaml`).
Settings: `PUBLIC_URL`, `ALLOWED_HOSTS`, `REPO_URL`, `DATA_DIR` (public usage counters only), `PORT`.

## Want this for your product?

Ketheros builds MCP servers for software products: the login bridge to your users' accounts,
intent tools designed around your product, hosting in the EU and care when your API changes.
[ketheros.com](https://ketheros.com)

## License

MIT
