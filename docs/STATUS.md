# Status

What is built, what has been proven to work, where the build differs from the design, and
what comes next. Last updated 2026-12-06.

## At a glance

- **The governed loop works and is tested:** propose, hard rules, rating, hold or publish,
  review, publish or reject, verify. 88 automated tests pass.
- **The containers start, and Keycloak imports the test realm.** Confirmed on the owner's
  machine on 2026-12-05. A third container (Caddy, for HTTPS) was added on 2026-12-06.
- **Signing in through Keycloak works, from the web pages and from Claude Code in Terminal.**
  Confirmed on the owner's machine on 2026-12-06. Claude Code (the Terminal version, 2.1.337)
  signed in as maria through Keycloak, and the server accepted the token and read her role.
  Web sign-in as maria was confirmed again in Chrome the same evening.
- **The Claude desktop app connects when the expert is on HTTPS.** Proven on 2026-12-06: a
  session in the app's Code tab signed in as maria and proposed. On plain `http` the app shows
  "Couldn't sign in."
- **It works across two machines.** The same day, with the expert on a Mac, jon signed in from
  a browser on a Windows computer on the same network.
- **There is now one way to run it,** with the address and passwords set in `.env` and no
  people or passwords in the repository. It starts blank (`./start.sh`, one first admin) or
  with a sample (`./start.sh sample`, five made-up people and 12 pages of written knowledge).
  All of this was built late on 2026-12-06. The owner started the sample on his Mac that night
  and reported it working; what exactly was checked was not recorded. The blank start and the
  Keycloak admin console are **not yet confirmed**.
- **The loop has run live, on 2026-12-06.** From the Claude desktop app at `https://localhost`,
  maria proposed "Tuesday sync"; at review level Balanced it went live unverified, and jon
  verified it in the web app. Ada set the review level to Cautious in the web app. Maria's next
  proposal, "Escalation contact", was held; jon published it from the approval list. Maria saw
  both as published from Claude Code. Rejecting has **not yet** been tried live, and every
  change was rated Low by the stub model.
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
| Report page: tokens the server's model has used (by period, by job, by day) and where the knowledge stands | Built, tested with a stand-in for the provider. **Not yet run** against the real model. |
| Lint is shown to users as the **health check** (quick and full). The rows below use the engineering word. | Renamed in the web app and the AI tools |
| Run log: every ingest and lint run, with its time, what set it off, and the result | Built, tested |
| Lint, code checks: broken links, missing sources, missing header fields, wrong folder, instruction-like text, duplicate titles, over-long pages; deep lint adds orphans, stale pages, links to missing pages, unreadable pages | Built, tested |
| Lint, quick mode after each publish and deep mode by hand or on the schedule setting | Built, tested. The timer that fires the schedule is **not yet run** in Docker. |
| Lint findings list, "not a problem" with a reason, and the ranked "check these first" list | Built, tested |
| Lint repairing a link whose page moved | Built, tested |
| Lint, AI checks: contradictions, near-duplicates, wrong type, out-of-date content, gaps | Written and tested with a scripted model, **not yet run** on a real model or real material |
| The six skills as users see them: propose, ask, health check, review, publish, reject. The team name setting and the connection name built from it | Built, tested |
| 20 MCP tools over HTTP, with a 401 that points clients to Keycloak | Built, smoke-tested with a stand-in for sign-in |
| Web API under `/api` | Built, tested with a stand-in for sign-in |
| Web app in React: about (what it is, how it works, setup, ABOM), health check, run log, report, my proposals, Review (waiting changes with the changes view beside the source, and unverified pages to verify), browse, settings, audit trail | Built; type-checked; clicked through in a real browser with a stand-in for sign-in |
| Docker Compose, Dockerfile, Keycloak test realm | Running in the earlier two-setup form; see the single-setup row below |
| Browser sign-in through Keycloak | Works. Confirmed by the owner on 2026-12-06. |
| AI client sign-in with a pre-registered client | Works from Claude Code in Terminal. Confirmed on 2026-12-06 once every group carried the stay-signed-in role. Works from the desktop app's Code tab over HTTPS. |
| HTTPS through Caddy, with its certificate authority kept in `caddy/data` | Ran on the owner's Mac on 2026-12-06, at `https://localhost` and at the Mac's network name. The Claude app connected and proposed through it. |
| Real model for ingest and rating | Written, **not yet run** |
| One setup: the address and passwords come from `.env`, the realm file is written at each start, `start.sh` starts it (`docs/OTHER-MACHINES.md` for a second machine) | Written; the realm step and the script are tested. Started on the owner's Mac on 2026-12-06 with the sample. |
| Blank or sample at start: a first admin from `.env`; a sample pack (`samples/support/`: five people, 15 sources, 12 pages, two waiting changes, a rejection, health check findings) loaded through the real propose, publish and verify steps; a "Sample data" notice in the web app | Built, tested. The sample was started on the owner's Mac on 2026-12-06 and reported working. A blank start is **not yet confirmed**. |

## Problems found on 2026-12-06

The first day of real sign-ins. Fixed means the fix is in the files; open means it is not solved.

| What happened | Cause | State |
|---|---|---|
| Claude Code went to Keycloak, the user signed in, and Claude Code then said it couldn't sign in. Keycloak's log: "Offline tokens not allowed for the user or client." | Claude Code asks Keycloak to keep it signed in. The test users did not carry the role that allows it. | **Fixed** in `keycloak/realm.json`: every group carries the role, and the realm caps those sessions at a day idle and a week in all. |
| The fix did not take on the first restart. Keycloak's log: "Realm already exists. Import skipped." | `docker compose down` keeps Keycloak's database, and Keycloak reads `realm.json` only into an empty one. | **Documented.** Use `docker compose down -v`, then `docker compose up --build`. This also clears the pages. |
| `claude mcp login support-expert` answered that the connection was "awaiting approval." | A connection that comes from a folder's `.mcp.json` has to be approved once inside Claude Code. | **Documented.** Run `claude` in the folder and approve it. |
| The Code tab of the Claude desktop app shows "support-expert: Couldn't sign in." No browser opens. Keycloak logs nothing. The server answers the session with 401. | The app will not open a sign-in address that is plain `http`. Its log shows the address was built with no error, and then nothing. With HTTPS it works. | **Fixed.** The expert now always runs on HTTPS, and the app connects. |
| The server now names one sign-in scope, `openid`. | Added during the search for the fault above. It was first blamed for the failure, wrongly: the "Invalid scopes" lines in Keycloak's log came from test requests, not from Claude Code. | **Kept** as a precaution. It is harmless and narrows what a client asks for. Not proven to be needed. |
| Keycloak's own Account page (`localhost:8080/realms/residentexpert/account`) shows "Something went wrong" for a test user. | Users loaded from `realm.json` do not get Keycloak's default roles. | **Open, low priority.** ResidentExpert does not use that page. The fix is a `realm.json` change and needs a full reset. |
| The owner could not sign in and saw "user is not authorized." | Not reproduced. Signing in as maria worked the same evening from Chrome, from the desktop app's browser pane, and from Claude Code. The screen that showed the message is not known. | **Open.** Next time, note the address in the browser's address bar. |
| The browser pane inside the Claude desktop app cannot finish a web sign-in. | The pane cancels the hop from the web app (port 8000) to Keycloak (port 8080). | **Not ours to fix.** Use Chrome or Safari for the web app. |

## Not built

In the design, with nothing in code yet:

- Lint proposing its own content fixes (merging duplicates, resolving a contradiction) as
  changes on the approval list. Lint flags these today; a person makes the fix.
- Lint's "gaps from unanswered questions" check, which needs a record of questions asked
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
| With the switch off, flagged sources surface in the next deep lint | Built: lint flags instruction-like text on the live page. | |
| Lint ranks the unverified pages during a deep run | The ranking is worked out fresh each time the Lint page opens | Always current, and needs no deep run first. |
| An admin runs deep lint by hand | An approver or an admin can | Approvers are the ones who act on the findings. |
| A removed-text rule for "a page deleted" | Only removed lines within a page | Ingest can't delete pages yet. |
| Web sessions that survive a restart | Held in memory | Fine for one machine. |
| Approvers have an approval list and an unverified list | One page, **Review**, with both as sections. Proposals show as waiting or live, never "published"; direct publish is called "skip the wait" | The owner found the two lists and the mixed words confusing after the live loop on 2026-12-06. See DECISIONS.md, Naming. |
| Automated tests for the web app | None yet; only a type check and a manual click-through | The server side of every action is tested through the API. |

## Things the owner has to do by hand

Two files can't be written to the owner's computer by a remote Claude session, by design:

- `.env`: copy from `.env.example` and fill in the required lines (the Keycloak admin
  password, the address, the first admin and their password, and for the sample, the sample
  password).
- `.mcp.json`: copy the connection text from the web app's Setup page.

Each machine that connects also has to be told once to trust the certificate (README, step 3).

The project is a public git repository, `io-world/ResidentExpert`. A remote Claude session can
commit on the owner's computer but cannot push. The owner pushes from Terminal.

## Next steps

In order:

1. **Page map.** A picture in the web app of the pages and the links between them, built from
   the pages. The owner asked for it on 2026-12-06. It shows no contributors, so it is not the
   knowledge map.
2. **Decide who the alpha is for** and what the test material is. See
   [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md).
3. **Run real ingest** with an API key against that material, and tune the prompts in
   `model.py`.
4. **Run lint's AI checks on real material** and tune the prompt in `model.py`. Then build lint's own proposed fixes.
5. **Hard-rule extraction and the first BU starter template.**
6. **Health dashboard, gate numbers, and spot checks.**
7. **Run the single setup, then try the Claude app from the second machine.** The web app
   already works from it.
8. **Custom skills and built-agent logins.**

This follows the build order in section 13 of the design doc.

## How to check the current state

```bash
cd server
pip install -r requirements-dev.txt
python -m pytest -q        # expect 74 passed
```

```bash
./start.sh sample          # then open https://<the name in RESIDENTEXPERT_HOST_NAME>
docker compose logs wiki   # the wiki server logs why it refuses any token
```
