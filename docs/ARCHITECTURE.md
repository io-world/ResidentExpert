# Architecture, as built

How the code is put together today. The intended design, including parts not built yet, is in
[ResidentExpert-Alpha-Design.md](ResidentExpert-Alpha-Design.md). What exists and what doesn't
is in [STATUS.md](STATUS.md).

## The containers

There is one way to run it. The address comes from `RESIDENTEXPERT_HOST_NAME` in `.env`; `localhost` is
used below as the example.

A third container, Caddy, sits in front of the two below and serves them over HTTPS: the
expert at `https://localhost` and Keycloak's sign-in pages at `https://localhost:8443`. It
answers whoever can reach the machine by that name. It makes its own certificate authority,
kept in `caddy/data`. The Claude desktop app will not start a sign-in over plain `http`, which
is why it is there. The server and Keycloak still talk to each other directly inside Docker.
Keycloak's admin console is not served through Caddy; it stays at
`http://localhost:8080/admin` on the machine running Docker.

A fourth container, `realm-setup`, runs for a moment at each start. `keycloak/realm.json` is a
template with no people and no passwords; `realm_setup.py` fills in the address and the first
admin from `.env`, adds a sample pack's people when there is one, and writes the file Keycloak
imports.

## Blank or sample

The product starts blank. `./start.sh sample` sets `RESIDENTEXPERT_SAMPLE`, and two things follow. The
realm step adds the pack's people, each with a fixed id. And at start-up, `sample.py` fills the
expert if it is empty: it swaps in a stand-in for the model that hands back the pack's
pre-written pages, then runs the pack's steps through `WikiService` as those people (propose,
publish, reject, verify, a settings change, a full health check). The fixed ids are what make
the history it writes belong to the people who later sign in. A marker file in the data folder
records the load, and the web app shows a "Sample data" notice while it is there. The pack
itself is in `samples/`, outside the product's code.

```
  browser ──────────────┐                 ┌──────────── AI client (Claude Code)
                        │                 │
                        ▼                 ▼
               ┌──────────────────────────────────┐        ┌──────────────┐
               │  wiki server  (port 8000)        │  keys  │  Keycloak    │
               │   web app     /  and  /api       │◀───────│  (port 8080) │
               │   MCP tools   /mcp               │        │  logins      │
               │   WikiService (the governed loop)│        │  roles       │
               │   git repository + SQLite        │        │  tokens      │
               └──────────────────────────────────┘        └──────────────┘
                        volume: wiki-data                   volume: keycloak-data
```

- Both ports are bound to `127.0.0.1`, so nothing is reachable from the network.
- People sign in at Keycloak. The wiki server never sees a password.
- The wiki server fetches Keycloak's public signing keys and checks every token itself.

## Code map

Everything is in `server/resident_expert/`.

| File | What it holds |
|---|---|
| `config.py` | Settings read from environment variables. Defaults match `docker-compose.yml`. |
| `auth.py` | `Caller` (who is calling and their roles), role checks, and `KeycloakVerifier` (token checks). |
| `pages.py` | `Page`: the header block and body. Where a page of a given type is filed. |
| `wiki_repo.py` | `WikiRepo`: reads and writes pages in the git repository, builds indexes and the log, commits. |
| `state.py` | `State`: SQLite store for proposals, page status, settings, the audit trail, the run log, lint findings, and token use. |
| `lint.py` | Lint's code checks, the repair of links whose page moved, and the ranking of unverified pages. No model calls. |
| `rules.py` | Hard rules, the instruction scan, and which ratings each review level holds. |
| `model.py` | The server's model: `StubModel` (no key needed) and `AnthropicModel`. Prompts live here. |
| `ready.py` | Waits until the wiki server and Keycloak both answer, then prints "ResidentExpert is ready." with the addresses. |
| `service.py` | `WikiService`: the governed loop. All role checks and rules are enforced here. |
| `server.py` | The 20 MCP tools, the timer that fires scheduled deep lint, and `build_app`, which assembles the whole application. |
| `web_api.py` | The JSON API under `/api` that the web app calls. Also serves the built web app. |
| `web_auth.py` | Browser sign-in through Keycloak, and server-side sessions. |

The web app is in `frontend/`: React, Vite, TypeScript, Tailwind CSS.

| File | What it holds |
|---|---|
| `src/api.ts` | The only module that talks to the server. Its types mirror `web_api.py`. |
| `src/auth.tsx` | Who is signed in, and `useLoad`, which pages use to fetch their data. |
| `src/router.tsx` | A small router built on the browser's history. No routing library. |
| `src/App.tsx` | Maps each address to a page. |
| `src/components/` | The layout (menu, sign out) and small shared pieces. |
| `src/pages/` | The pages, grouped: home, pages, about, about ABOM, setup, health check, run log, report, my proposals, approvals, admin, sign-in. There is no Propose page: proposing is done from an AI client. |
| `src/index.css` | Colours, fonts, the margin rule for page status, and wiki page typography. |

The Docker build compiles the web app in a Node stage and copies the result into the Python
image, so there is still one wiki container.

**The rule that keeps this safe:** `service.py` has no dependency on MCP or the web. Both front
ends are thin layers that work out who the caller is and then call the same `WikiService`
methods. Every method checks the caller's role itself. A new front end, or a mistake in one,
can't skip a check. The web app hides menu items a role can't use, but that is only for
convenience: the server refuses the call either way.

## The loop, in code

`WikiService.propose(caller, title, source_text)`:

1. Requires the contributor role.
2. Takes the processing lock, so one change is handled at a time.
3. Runs `rules.instruction_scan` on the source.
4. `_ingest`: asks the model which existing pages are related, then for the page changes.
   Turns the answer into checked changes: validates the page type, matches updates to existing
   pages by id, and treats a "create" that lands on an existing file as an update.
5. Runs `rules.evaluate` on the changes.
6. If no hard rule fired, asks the model for a rating. If that fails, the change is held.
7. `_gate` decides hold or publish from the settings, the rules, the rating, and whether the
   caller has direct publish.
8. Saves the proposal. If not held, `_apply` writes it into the wiki.
9. Returns a summary to the proposer.

`WikiService.publish(caller, proposal_id)`:

1. Requires the approver role, and refuses the proposer (two-person rule).
2. Up-to-date check: if any touched page changed since the draft, redrafts. If the redraft
   differs, stores it, marks it "changed since review," and returns without publishing.
3. `_apply` with the approver.

`_apply` writes the source into `raw/`, writes each page with a header that code fills in,
updates page status in the state store, rebuilds the indexes and log, and makes one commit.

## Where things are stored

**The git repository** (`/data/wiki-repo` in the container):

```
schema.md
raw/documents/YYYY-MM-DD--title.md      sources, never edited
wiki/index.md, wiki/log.md              built by code
wiki/<folder>/index.md                  built by code
wiki/<folder>/<page>.md                 pages
```

**SQLite** (`/data/state.sqlite3`):

| Table | Holds |
|---|---|
| `proposals` | Every proposal: who, the source, the drafted changes, rules fired, rating, status, decision, commit |
| `page_status` | Per page id: verified or unverified, who made the unverified changes, who last verified |
| `settings` | Admin settings that differ from the defaults |
| `audit` | Who did what, and when |

Page status lives in SQLite and is stamped into each page header on publish and verify.

## Signing in

**AI clients** send a bearer token on every call to `/mcp`. With no token, the server answers
401 and points to `/.well-known/oauth-protected-resource/mcp`, which names Keycloak. The client
runs the login with its pre-registered client ID (`claude-code`) and comes back with a token.

**Browsers** go through `web_auth.py`. The web app first asks `/api/me`; a 401 means signed out,
and it shows a sign-in page that links to `/login`.

1. `/login` redirects to Keycloak with a one-time state and a PKCE challenge.
2. Keycloak sends the browser back to `/auth/callback` with a one-time code.
3. The server trades the code for tokens, calling Keycloak directly inside Docker.
4. The tokens stay on the server. The browser gets a random, HttpOnly session cookie.
5. On each request the server re-checks the token and refreshes it when it expires, so a role
   change in Keycloak takes effect within minutes.
6. `/api/me` hands the web app a per-session token. Every request that changes something must
   send it in the `X-CSRF-Token` header.

Both paths end at the same place: `caller_from_claims` reads the roles from the token's
`resource_access["resident-expert-wiki"]["roles"]`.

## Keycloak test realm

`keycloak/realm.json` defines:

| Client | Purpose |
|---|---|
| `resident-expert-wiki` | Holds the wiki's roles. Nothing logs in as it. |
| `resident-expert-web` | Browser sign-in for the web pages. |
| `claude-code` | The pre-registered AI client. |

Both login clients have an audience mapper that adds the expert's address (`https://<RESIDENTEXPERT_HOST_NAME>/mcp`) to tokens.
Roles: `reader`, `contributor`, `approver`, `admin`, `direct_publish`.

People get roles through groups, never directly:

| Group | Roles it carries |
|---|---|
| Readers (default for new users) | `reader` |
| Contributors | `contributor` |
| Approvers | `approver` |
| Senior approvers | `approver`, `direct_publish` |
| Admins | `admin` |

Keycloak works out a person's roles from their groups and puts the roles in the token. The
server reads only the roles, so it doesn't know or care about group names.

One realm serves one BU. A second BU gets its own realm (its own signing keys, users and
groups) and its own copy of the server pointed at that realm.

Keycloak imports this file only into an empty database. After changing it, run
`docker compose down -v` before starting again.

## Settings

Stored in SQLite, changed from the Settings page or the `update_setting` tool, admin only.
Every change is written to the audit trail.

| Key | Default |
|---|---|
| `review_before_publishing` | on |
| `review_level` | balanced |
| `critical_types` | procedure, decision |
| `watch_words` | none |
| `max_pages_touched` | 5 |
| `rubric_prompt` | a generic prompt |

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `RESIDENTEXPERT_DATA_DIR` | `/data` | Where the git repository and SQLite file live |
| `RESIDENTEXPERT_PUBLIC_URL` | `https://<RESIDENTEXPERT_HOST_NAME>` in Docker | The address a person types into a browser |
| `RESIDENTEXPERT_RESOURCE_URL` | `https://<RESIDENTEXPERT_HOST_NAME>/mcp` in Docker | The address tokens must be issued for |
| `RESIDENTEXPERT_ISSUER_URL` | `https://<RESIDENTEXPERT_HOST_NAME>:8443/realms/residentexpert` in Docker | Keycloak, as a browser sees it |
| `RESIDENTEXPERT_JWKS_URL` | `http://keycloak:8080/realms/residentexpert/protocol/openid-connect/certs` | Keycloak's keys, as the server reaches them |
| `RESIDENTEXPERT_ROLES_CLIENT` | `resident-expert-wiki` | The Keycloak client that carries the roles |
| `RESIDENTEXPERT_WEB_CLIENT` | `resident-expert-web` | The Keycloak client for browser sign-in |
| `RESIDENTEXPERT_MODEL_PROVIDER` | `stub` | `stub` or `anthropic` |
| `RESIDENTEXPERT_MODEL_NAME` | `claude-sonnet-5-5` | Model for ingest and rating |
| `RESIDENTEXPERT_MODEL_BASE_URL` | empty | Set to use a different model endpoint |
| `ANTHROPIC_API_KEY` | empty | Needed when the provider is `anthropic` |
| `RESIDENTEXPERT_ALLOWED_HOSTS` | `localhost:*,127.0.0.1:*` | Host names the MCP endpoint accepts |

## Tests

`server/tests/`, run with `python -m pytest -q` from `server/`.

| File | Covers |
|---|---|
| `test_loop.py` | The governed loop, using a scripted model |
| `test_auth.py` | Token checks, using a locally generated signing key |
| `test_api.py` | The web API, with sign-in replaced by a stand-in |

Any change to `service.py`, `rules.py`, `auth.py`, or `web_api.py` should come with a test.

The web app has no automated tests of its own yet. `npm run build` type-checks it, and it was
clicked through in a real browser against the server with a stand-in for sign-in.
