# Status

What is built, what has been proven to work, where the build differs from the design, and
what comes next. Last updated 2026-12-05.

## At a glance

- **The governed loop works and is tested:** propose, hard rules, rating, hold or publish,
  review, publish or reject, verify. 29 automated tests pass.
- **The two containers start, and Keycloak imports the test realm.** Confirmed on the owner's
  machine on 2026-12-05.
- **Signing in through Keycloak has not been run yet,** from the web pages or from an AI
  client. That is the next thing to prove.
- **Real AI ingest has not been run.** The default is a stub model that needs no API key.

## Built

| Area | State |
|---|---|
| Token checks: signature, issuer, expiry, audience; roles on every call | Built, tested |
| Wiki storage: page-type folders, page headers, indexes and log built by code, git history | Built, tested |
| Propose, with the server drafting page changes | Built, tested with a scripted model |
| Hard rules: critical page type, pages touched, removed text, changed figure, type change, watch words | Built, tested |
| Instruction scan | Built, tested |
| "Review before publishing" switch and the review level | Built, tested |
| Approval list, changes view, publish, reject, withdraw, two-person rule | Built, tested |
| Up-to-date check before publishing | Built, tested |
| Direct publish, with its always-held cases | Built, tested |
| Page-level verified and unverified status, verify, "verified only" reads | Built, tested |
| Audit trail | Built, tested |
| 16 MCP tools over HTTP, with a 401 that points clients to Keycloak | Built, smoke-tested with a stand-in for sign-in |
| Web API under `/api` | Built, tested with a stand-in for sign-in |
| Web app in React: propose, approval list with changes beside the source, verify, browse, settings, audit trail | Built; type-checked; clicked through in a real browser with a stand-in for sign-in |
| Docker Compose, Dockerfile, Keycloak test realm | Running |
| Browser sign-in through Keycloak | Written, **not yet run** |
| AI client sign-in with a pre-registered client | Configured, **not yet run** |
| Real model for ingest and rating | Written, **not yet run** |

## Not built

In the design, with nothing in code yet:

- Lint, quick and deep, and everything that depends on it: the ranked unverified list,
  contradiction and duplicate detection, proposed fixes
- Extracting hard rules from the rubric prompt (rules are set directly as settings for now)
- BU starter templates
- Rate-twice
- Two-stage ingest
- Revert
- Health dashboard and the four gate numbers
- Preview of a prompt edit
- Spot checks
- Knowledge map
- Custom skills
- Logins and rate limits for built agents
- The "at least two approvers" warning
- Read limits and read logging
- Search

## Where the build differs from the design

| Design | Build | Why |
|---|---|---|
| Two-factor login on | Off in the test realm | Less friction on first runs. Turn on before real use. |
| Hard rules extracted from the rubric prompt | Set directly: critical types, watch words, page limit | Extraction needs a model call and a confirmation screen. Not built yet. |
| Up-to-date check compares against the moment the approver reviewed | Compares against the moment the proposal was drafted | Simpler, and stricter: it can only cause an extra review, never a missed one. |
| Sources filed by kind under `raw/` (meetings, documents, tickets) | Everything goes to `raw/documents/` | No source-type picker yet. |
| With the switch off, flagged sources surface in the next deep lint | They are recorded in the proposal and the audit trail only | Deep lint is not built. |
| A removed-text rule for "a page deleted" | Only removed lines within a page | Ingest can't delete pages yet. |
| Web sessions that survive a restart | Held in memory | Fine for one machine. |
| Automated tests for the web app | None yet; only a type check and a manual click-through | The server side of every action is tested through the API. |

## Things the owner has to do by hand

Two files can't be written to the owner's computer by a remote Claude session, by design:

- `.env`: copy from `.env.example` and set a Keycloak admin password.
- `.mcp.json`: copy from `mcp-config-example.json`, only if connecting Claude Code.

The project is not a git repository yet.

## Next steps

In order:

1. **Prove sign-in.** Open `localhost:8000`, sign in as each test user, and run the loop in the
   browser. Fix whatever the first real exchange with Keycloak turns up.
2. **Decide who the alpha is for** and what the test material is. See
   [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md).
3. **Run real ingest** with an API key against that material, and tune the prompts in
   `model.py`.
4. **Quick lint**, then deep lint with the ranked unverified list.
5. **Hard-rule extraction and the first BU starter template.**
6. **Health dashboard, gate numbers, and spot checks.**
7. **Prove the AI client connection** (step 5 in the README).
8. **Custom skills and built-agent logins.**

This follows the build order in section 13 of the design doc, with sign-in moved to the front
because it is the remaining unknown.

## How to check the current state

```bash
cd server
pip install -r requirements-dev.txt
python -m pytest -q        # expect 29 passed
```

```bash
docker compose up --build  # then open http://localhost:8000
docker compose logs wiki   # the wiki server logs why it refuses any token
```
