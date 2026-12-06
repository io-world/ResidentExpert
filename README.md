# ResidentExpert

The subject matter expert brain of a business unit: a governed, AI-maintained wiki that any
person's AI agent can work from.

ABOM (the Agentic Business Operating Model) is the framework. ResidentExpert is the proof.

## Documentation

| File | What it covers |
|---|---|
| [docs/STATUS.md](docs/STATUS.md) | What is built, what is tested, and what comes next |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Every decision and why, including options turned down |
| [docs/OPEN-QUESTIONS.md](docs/OPEN-QUESTIONS.md) | What is undecided, untested, or needed before real data |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How the code fits together |
| [docs/ResidentExpert-Alpha-Design.md](docs/ResidentExpert-Alpha-Design.md) | The full intended design, with a glossary |
| [docs/RESEARCH-NOTES.md](docs/RESEARCH-NOTES.md) | What the research found and what was done about it |
| [CLAUDE.md](CLAUDE.md) | Notes for Claude when working in this folder |

## What is in this first build

| Area | Status |
|---|---|
| Logins and roles checked on every call (Keycloak tokens: signature, issuer, expiry, audience) | Built and tested |
| Wiki storage: page-type folders, page headers, indexes and log built by code, git history | Built and tested |
| Propose, with the server drafting the page changes | Built and tested with a scripted model |
| Hard rules: critical page types, changed figures, removed text, page count, type change, watch words | Built and tested |
| Instruction scan for text aimed at an AI or hidden from a reader | Built and tested |
| "Review before publishing" switch and the review level (cautious, balanced, flexible) | Built and tested |
| Approval list, changes view, publish, reject, withdraw, two-person rule | Built and tested |
| Up-to-date check before publishing | Built and tested |
| Direct publish for senior approvers | Built and tested |
| Page-level verified / unverified status, verify, "verified only" reads | Built and tested |
| Audit trail | Built and tested |
| Web app (React): sign in, propose, approval list with the changes view, verify, browse, settings, audit trail | Built; clicked through in a real browser with a stand-in for sign-in |
| Docker Compose with two containers, and the Keycloak test realm | Running: both containers start and the realm imports |
| Signing in through Keycloak, from the web pages or an AI client | **Not yet run** |
| Real AI ingest and rating through the Anthropic API | Written, **not yet run** (needs an API key) |

Not built yet: lint (quick and deep), the health dashboard, spot checks and the gate numbers, BU starter
templates, extracting hard rules from the rubric prompt, rate-twice, two-stage ingest, revert,
custom skills, and logins for built agents.

## Run it

You need Docker Desktop. Claude Code is only needed for the optional last step.

**1. Create your local settings file**

```bash
cd ResidentExpert
cp .env.example .env
```

Open `.env` and set `KEYCLOAK_ADMIN_PASSWORD` to a password of your own. This file stays on
your machine and is ignored by git.

**2. Start the two containers**

```bash
docker compose up --build
```

- Wiki server: http://localhost:8000/mcp
- Keycloak: http://localhost:8080 (admin console at /admin; sign in as `admin` with the
  password you set)

Both are bound to this machine only. Nothing is reachable from the network.

**3. Open the web pages**

Go to http://localhost:8000 in your browser. It sends you to the Keycloak login page. Sign in
as one of the test users below.

**4. Try the loop**

1. Sign in as **maria** and open **Propose**. Paste some meeting notes and submit. With the
   stub model the change is rated Low and goes live as unverified.
2. Sign out, sign in as **jon**, and open **Unverified**. Read the page, then click Verify.
3. Sign in as **ada**, open **Settings**, and set the review level to Cautious.
4. Propose again as maria. This time it waits. As jon, open the **Approval list**, look at the
   changes beside the source, and publish or reject it.

To switch users, use Sign out. It also signs you out of Keycloak.

**If you change `keycloak/realm.json`**

Keycloak only imports the realm file into an empty database. After editing it, wipe and restart:

```bash
docker compose down -v
docker compose up --build
```

This also clears the wiki, which is fine while testing.

**5. Optional: connect Claude Code**

Claude Code reads a `.mcp.json` file in the project folder. Create it from the example:

```bash
cp mcp-config-example.json .mcp.json
```

It registers the server with the pre-registered client and callback port. It works in the Claude
desktop app's Code tab and in the `claude` command line.

- **Desktop app:** open the Code tab, start a Local session in this folder, and approve the
  `resident-expert` server when asked.
- **Command line:** run `claude` from this folder and approve the server when asked.

To register it yourself instead, for use from any folder:

```bash
claude mcp add --scope user --transport http --client-id claude-code --callback-port 9876 \
  resident-expert http://localhost:8000/mcp
```

Then run `/mcp`, choose `resident-expert`, and authenticate. A browser opens the
Keycloak login page. Sign in as one of the test users.

Ask Claude Code to call `whoami`. It should report the user and their role.

## Test users

| User | Role | Can |
|---|---|---|
| maria | contributor | Read and propose |
| jon | approver | Also review, publish, reject and verify |
| sam | approver with direct publish | Also publish their own non-critical changes directly |
| rita | reader | Read only |
| ada | admin | Change settings |

Their passwords were generated for this project and are in `keycloak/realm.json`, under each
user's `credentials`. They are test accounts for this local realm only.

## If sign-in fails

Signing in through Keycloak has not been run yet, so the first attempt is the test. The wiki
server logs the reason whenever it refuses a token. To see it:

```bash
docker compose logs wiki
```

Things to watch for:

- **The web page says "Sign-in did not complete."** Check the wiki log for a line starting
  `token refused` or `Keycloak token request failed`, and note what follows it.

- **Claude Code and a pre-registered client.** Some Claude Code versions have had bugs with
  `--client-id`. If it reports that the server "does not support dynamic client registration",
  update Claude Code and add the server again.
- **Scopes.** If Keycloak shows an "invalid scope" error on the login page, note the scope it
  names. It then needs adding to the `claude-code` client in Keycloak.
- **Audience.** If login works but every tool call returns 401, the token is missing the wiki's
  address in its audience. Check the `wiki-audience` mapper on the `claude-code` client.
- **Two-factor is off in this test realm** so the first run has less friction. The design calls
  for it. To turn it on: in the realm, go to Authentication, then Required actions, and set
  "Configure OTP" as a default action.

## Using the real AI model

By default the server uses a stub model that needs no key. It files each source as a single
page and rates everything Low, which is enough to try the governed loop but does not merge
knowledge into existing pages.

To use a real model, edit `.env`:

```
RE_MODEL_PROVIDER=anthropic
ANTHROPIC_API_KEY=your-key
```

Then restart with `docker compose up`.

## Run the tests

```bash
cd server
pip install -r requirements-dev.txt
python -m pytest -q
```

## Work on the web app

The web app is React, built with Vite, TypeScript, and Tailwind CSS. Docker builds it for you.
To work on it with instant reloads, keep the containers running and start the dev server:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards the API and sign-in to the wiki server on
port 8000. Before finishing, run `npm run build`, which also type-checks.

Sign-in sends the browser back to port 8000, not 5173. After signing in there, reload the
5173 tab and it will pick up the session.

## Layout

```
docker-compose.yml        the two containers
.env.example              copy to .env for local settings (the .env file is not for git)
mcp-config-example.json   copy to .mcp.json to register the server for Claude Code
keycloak/realm.json       test realm: roles, users, the pre-registered AI client
server/
  resident_expert/
    auth.py               token checks and roles
    pages.py              page headers and where pages are filed
    wiki_repo.py          the wiki's files in git; indexes and log built by code
    state.py              proposals, page status, settings, audit trail (SQLite)
    rules.py              hard rules and the instruction scan
    model.py              the server's model for ingest and rating
    service.py            the governed loop
    server.py             the MCP tools, and the app that serves everything
    web_api.py            the JSON API the web app calls; serves the built web app
    web_auth.py           browser sign-in through Keycloak
  tests/                  tests of the loop, token checking, and the web API
frontend/                 the React web app
  src/api.ts              the only module that talks to the server
  src/pages/              one file per group of pages
  src/components/         the layout and small shared pieces
docs/                     design, decisions, status, open questions, architecture, research
CLAUDE.md                 notes for Claude when working in this folder
```
