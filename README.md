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
| `start_demo` | creates your private sandbox, returns its id | read-only (changes nothing others see) |
| `switch_role` | viewer, editor or admin, only when you ask for it | write (a change of rights should ask) |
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

Docker on your own server:

```bash
cp .env.example .env   # set DEMO_BIND, PUBLIC_URL, ALLOWED_HOSTS
make deploy            # builds and starts the container
```

Every setting is explained in `.env.example`. There are no secrets to manage.

## What this demo leaves out on purpose

The demo is small so you can read it in ten minutes. A production server for a real product
adds the parts that take the actual work:

- **Login through your own identity provider** (OAuth), so every call runs as a real user
  with the rights that user has in your product. No shared keys, no role-switch tool.
- **Tools designed from your API and your users' jobs**, then tested against real prompts
  until the assistant picks the right tool with the right arguments.
- **Your permission model carried through**: tenants, teams and object-level rights,
  enforced on the server, not left to the model.
- **Durable approvals and audit**: confirmations and logs stored in your system, exportable
  for compliance.
- **Operations**: rate limits per user and tenant, monitoring, alerting, EU hosting.
- **Directory listings**: passing the Claude and ChatGPT directory reviews, and updates
  when your API or the MCP spec changes.

## Want this for your product?

Ketheros builds MCP servers for software products: the login bridge to your users' accounts,
intent tools designed around your product, hosting in the EU and care when your API changes.
[ketheros.com](https://ketheros.com)

## License

MIT
