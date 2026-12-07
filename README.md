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
| [docs/SETUP.md](docs/SETUP.md) | Connect your AI client and use each skill |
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
| Skip the wait (direct publish) for senior approvers | Built and tested |
| Page-level verified / unverified status, verify, "verified only" reads | Built and tested |
| Audit trail | Built and tested |
| Web app (React): sign in, about (what it is, how it works, setup, ABOM), health check, run log, report, my proposals, Review (waiting changes with the changes view, and unverified pages to verify), browse, settings, audit trail | Built; clicked through in a real browser with a stand-in for sign-in |
| Docker Compose: the expert, Keycloak, and Caddy for HTTPS, with the Keycloak test realm | Running |
| Signing in through Keycloak, from the web pages or an AI client | **Not yet run** |
| Real AI ingest and rating through the Anthropic API | Written, **not yet run** (needs an API key) |

Not built yet: lint proposing its own fixes, the health dashboard, spot checks and the gate numbers, BU starter
templates, extracting hard rules from the rubric prompt, rate-twice, two-stage ingest, revert,
custom skills, and logins for built agents.

## Run it

You need Docker Desktop. The Claude desktop app (or Claude Code in Terminal) is needed to propose.

**1. Create your settings file**

```bash
cd ResidentExpert
cp .env.example .env
```

Open `.env` and fill in the required lines. This file stays on your machine and is ignored by
git.

| Line | What to put |
|---|---|
| `KEYCLOAK_ADMIN_PASSWORD` | A password of your own for the Keycloak admin, who manages people and groups |
| `RESIDENTEXPERT_HOST_NAME` | The name people reach this expert by, in lower case. On a server, its name (`support.example.com`). On a Mac at home, its network name (`macbook-pro.local`; run `scutil --get LocalHostName` and add `.local`). To try it on one machine only, `localhost` |
| `RESIDENTEXPERT_FIRST_ADMIN` and `RESIDENTEXPERT_FIRST_ADMIN_PASSWORD` | A user name and a password (12 characters or more) for the first person who can sign in. They are an admin and an approver, and they add everyone else |
| `RESIDENTEXPERT_SAMPLE_PASSWORD` | Only for the sample: one password of your own, 12 characters or more, shared by its five made-up people |

There is one way to run ResidentExpert, and it is the way an organization runs it: on a
machine people reach over a network, on HTTPS, with passwords you set. There are no people and
no passwords in this repository.

**2. Start it: blank, or with the sample**

```bash
./start.sh            # a blank expert: no pages, and only the first admin
./start.sh sample     # the sample: five made-up people and a team's written knowledge
```

Start with the sample to see how it works. It fills every screen: pages, changes waiting under
Review, a rejected proposal, health check findings, and the history behind them. A notice at
the top of every page says it is sample data. See [samples/README.md](samples/README.md).
Start blank to put your own team's knowledge in. Changing from one to the other clears the
data, and `start.sh` asks first.

`start.sh` checks Docker and your settings, stops anything left over from last time, and starts
everything in this window. Use it every time. Stop with Ctrl+C. The first start takes a minute
or two while Keycloak loads. Wait for the terminal to print **"ResidentExpert is ready."** with
the addresses.

- The expert (web app and AI clients): `https://<your name>`
- Keycloak sign-in: `https://<your name>:8443`
- Keycloak admin console: http://localhost:8080/admin, on this machine only (sign in as `admin`
  with the password you set)

To start again from empty, add `fresh`: `./start.sh fresh` or `./start.sh sample fresh`. It
clears the pages, the proposals and Keycloak's data, and keeps the certificate. You need it
after changing a password line or `keycloak/realm.json`, because Keycloak reads its setup only
into an empty database. If you change `RESIDENTEXPERT_HOST_NAME`, `start.sh` notices and asks before
clearing.

Each ResidentExpert belongs to one team and is addressed by that team's name. The test setup is
Support's expert. To change it, set `RESIDENTEXPERT_TEAM_NAME` in `.env`.

**Who can reach it.** Any machine that can reach this one by the name in `RESIDENTEXPERT_HOST_NAME`, on
ports 443 and 8443. With `localhost`, that is this machine only. With a network name, it is
everyone on that network, and your passwords are what keep them out. Don't run it on a network
you don't trust.

**3. Trust the certificate, once per machine**

The expert runs on HTTPS, because the Claude desktop app will not start a sign-in over plain
`http`. Caddy makes a certificate authority for this and keeps it in `caddy/data` (ignored by
git; it holds a private key, so keep that folder to yourself). Tell each machine that connects
to trust it. On the Mac running Docker, from the project folder:

```bash
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain caddy/data/caddy/pki/authorities/local/root.crt
```

On a Windows machine, copy that one `root.crt` file over (it holds no secret), then in
PowerShell as administrator:

```powershell
certutil -addstore -f Root root.crt
```

Then quit and reopen the browser and the Claude app. The certificate authority survives
`./start.sh fresh`. If you delete `caddy/data`, a new one is made and this step is needed
again. To undo it later, delete "Caddy Local Authority" from Keychain Access (Mac, under
System) or from Trusted Root Certification Authorities in `certmgr.msc` (Windows).

A real deployment would use a certificate from the organization's own authority or a public
one in place of this step.

**Open the web pages**

Go to `https://<your name>` in a browser. It sends you to the Keycloak login page. Sign in as
your first admin, or with the sample, as one of the sample people below.

[docs/OTHER-MACHINES.md](docs/OTHER-MACHINES.md) covers reaching it from a second computer
and what to check when that fails.

**4. Connect your AI client and try the loop**

Proposing is done from an AI client, not the web app. Follow
[docs/SETUP.md](docs/SETUP.md): it connects Claude Code, lists the skills, and runs the
whole loop with the sample people (maria proposes from Claude Code; jon verifies and publishes in the web app; ada
changes the review level).

To switch users, use Sign out. It also signs you out of Keycloak.

**5. Other ways to register the server**

The setup guide uses a `.mcp.json` file in the project folder. To register the server for use from
any folder instead, with the `claude` command line:

```bash
claude mcp add --scope user --transport http --client-id claude-code --callback-port 9876 \
  support-expert https://<your name>/mcp
```

## People

**A blank expert** starts with one person: the first admin from `.env`. They can change the
settings, and publish, reject and verify other people's changes. The two-person rule still
holds, so their own proposals need a second approver to verify or publish them.

**Adding a person:** on the machine running Docker, open the Keycloak admin console at
http://localhost:8080/admin and sign in as `admin` with your `KEYCLOAK_ADMIN_PASSWORD`. Pick
the `residentexpert` realm, create the user, set a password under **Credentials**, then open
their **Groups** tab and click **Join group**. New people start in Readers automatically.

| Group | Can |
|---|---|
| Readers | Read and ask |
| Contributors | Also propose |
| Approvers | Also review, publish, reject and verify |
| Senior approvers | Also skip the wait for their own routine changes |
| Admins | Change settings |

Permissions come from groups. Each group carries a role, and people get roles only by being in
a group.

**The sample** adds five made-up people, one per group: maria (Contributors), jon (Approvers),
sam (Senior approvers), rita (Readers) and ada (Admins). All five sign in with your
`RESIDENTEXPERT_SAMPLE_PASSWORD`. See [samples/README.md](samples/README.md).

## If sign-in fails

Signing in works from the web app, from the Claude desktop app, and from Claude Code in
Terminal (proven 2026-12-06). The fixes for the problems met so far
are in the table at the end of [docs/SETUP.md](docs/SETUP.md). The wiki server logs the reason
whenever it refuses a token. To see it:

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
RESIDENTEXPERT_MODEL_PROVIDER=anthropic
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
docker-compose.yml        the containers
start.sh                  the one command that starts it
samples/                  the sample pack: a made-up team's people, sources and pages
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
    lint.py               lint's code checks, link repair, and the "check these first" ranking
    model.py              the server's model for ingest and rating
    service.py            the governed loop
    server.py             the MCP tools, and the app that serves everything
    web_api.py            the JSON API the web app calls; serves the built web app
    web_auth.py           browser sign-in through Keycloak
    ready.py              prints "ResidentExpert is ready." once both containers answer
  tests/                  tests of the loop, token checking, and the web API
frontend/                 the React web app
  src/api.ts              the only module that talks to the server
  src/pages/              one file per group of pages
  src/components/         the layout and small shared pieces
docs/                     design, decisions, status, open questions, architecture, research
CLAUDE.md                 notes for Claude when working in this folder
```
