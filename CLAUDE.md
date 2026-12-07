# ResidentExpert: notes for Claude

Read this first when working in this folder.

## What this project is

ResidentExpert is the subject matter expert brain of a business unit (BU): a governed,
AI-maintained wiki that any person's AI agent can work from. People contribute sources, the
server's AI writes the pages, and important changes need a second person before they go live.

ABOM (the Agentic Business Operating Model) is the owner's framework. ResidentExpert is the
build that proves it. The owner is Randy Hesse.

## Where to look

| For | Read |
|---|---|
| How to run it | `README.md` |
| What exists, what is tested, and what to do next | `docs/STATUS.md` |
| Every decision and why, including options turned down | `docs/DECISIONS.md` |
| What is undecided, untested, or risky | `docs/OPEN-QUESTIONS.md` |
| How to connect an AI client and use the skills | `docs/SETUP.md` |
| How the code fits together | `docs/ARCHITECTURE.md` |
| The full intended design and the glossary | `docs/ResidentExpert-Alpha-Design.md` |
| What the research found | `docs/RESEARCH-NOTES.md` |

Read `docs/STATUS.md` and `docs/DECISIONS.md` before proposing changes. Many alternatives were
already considered and turned down, and the reasons are written there.

## Commands

```bash
# Tests. Run from server/. Expect every test to pass.
cd server && python -m pytest -q

# Web app: build (also type-checks), or run with instant reloads
cd frontend && npm install && npm run build
cd frontend && npm run dev

# Run everything. Use start.sh, not docker compose by hand: it checks .env first.
./start.sh            # a blank expert: no pages, only the first admin
./start.sh sample     # the sample pack: five made-up people and written knowledge

# Start again from empty (needed after editing keycloak/realm.json or a password line)
./start.sh fresh
./start.sh sample fresh

# Why did the server refuse a token?
docker compose logs wiki
```

There is one way to run it, and no separate private mode: the address comes from
`RESIDENTEXPERT_HOST_NAME` in `.env` (`localhost` to try it on one machine), and Caddy serves the web pages
at `https://<that name>` and Keycloak sign-in at `https://<that name>:8443`. Keycloak's admin
console is at http://localhost:8080/admin on the machine running Docker. The expert has to be
on HTTPS: the Claude desktop app will not start a sign-in over plain http.

## Rules that must hold

These come from decisions the owner made. Don't change them without asking.

1. **Every role check and rule lives in `service.py`.** The MCP tools and the web pages are
   thin layers over it. Never put a permission check only in a front end.
2. **The server enforces permissions on every call.** Never rely on a client to hide anything.
3. **Code owns governance; the AI owns content.** The AI writes page titles, descriptions,
   topics, aliases, and bodies. Code writes ids, status, critical flags, sources, and dates.
   Hard rules are plain code, never a model call.
4. **Pages in git are the source of truth.** Indexes, the log, and any future search index are
   built from the pages.
5. **The six skills are fixed: propose, ask, health check, review, publish, reject.** Ingest
   is the step behind propose, not a skill a user calls. The engineering words (query, lint,
   wiki) stay in code, file names, and setting keys, and never appear where a user or an AI
   client can see them. New abilities go on top as custom skills and must go through propose.
6. **No experimental Keycloak features.** AI clients are registered by hand; an audience
   mapper ties tokens to the wiki.
7. **Two-person rule.** An approver can't publish their own proposal or verify their own
   changes. The server's own account can never approve or verify.
8. **Fail closed.** If a check or the rating fails, the change is held.
9. **"Review before publishing" off means nothing is held,** with no exceptions.
10. **No LangGraph or other agent framework.**
11. **Optional features are admin settings that start off:** rate-twice, two-stage ingest,
    spot checks, the knowledge map.
12. **No BU-specific logic in code.** What differs per BU belongs in a starter template.
13. **Front ends are built with React.** This is the owner's standing choice for any front end.
    Here that means React, Vite, TypeScript, and Tailwind CSS, in `frontend/`.

## Words to use

Use business terms anywhere a user can see them. The glossary in section 15 of the design doc
maps each one to its engineering term and to git.

| Say | Not |
|---|---|
| propose | submit |
| Review (an approver's one page: waiting to go live, and live but unverified) | approval list, to check, pending queue |
| changes view | diff |
| processing | merge queue |
| up-to-date check | freshness check |
| review before publishing | hold on, hold off |
| review level | slider, gate setting |
| waiting, live (a proposal's status) | held, pending, blocked, approved, published (as a status) |
| verified, unverified (a live page's status) | approved, draft |
| publish (only the approver's action on a waiting change) | approve |
| skip the wait (the permission for senior approvers) | direct publish |
| ask | query |
| pages | the wiki |
| the team's expert, or the team's name ("Support") | the BU's brain, the wiki |
| health check | lint |
| quick health check, full health check | quick lint, deep lint |

## How to work here

- **Add a test with any change to `service.py`, `rules.py`, `auth.py`, or `web_api.py`.** Tests use a
  scripted model, so they need no API key and no Docker.
- **Keep page content inert in the web app.** It comes from sources and from the AI. Let React
  escape it, render markdown with `react-markdown` and no raw-HTML plugin, and never use
  `dangerouslySetInnerHTML`.
- **Only `frontend/src/api.ts` talks to the server.** Components never call `fetch`. Its types
  mirror `server/resident_expert/web_api.py`, which is the source of truth.
- **The web app follows a small visual system** in `frontend/src/index.css`: a sans face for the
  system's voice and a serif face for the team's knowledge; a solid margin rule for verified and
  a dashed one for unverified. Fonts are bundled, not loaded from the internet, so the app works
  on a private network.
- **Never log tokens, passwords, or source text.** Log reasons, not secrets.
- **Keep the code readable.** It is prototype-grade Python in plain classes. Prefer a clear
  function over a clever one, and say why in a comment when the reason isn't obvious.
- **When the design and the build differ, record it** in the "Where the build differs from the
  design" table in `docs/STATUS.md`.
- **When a decision is made, record it** in `docs/DECISIONS.md` with the reason, and move it out
  of `docs/OPEN-QUESTIONS.md`.
- **Keep the design doc as the source of truth for the design.** Bump its draft version when it
  changes.

## Things to know

- **`.env` and `.mcp.json` are created by the owner by hand,** from `.env.example` and
  `mcp-config-example.json`. A remote Claude session can't write them.
- **There are no people and no passwords in the repository.** `keycloak/realm.json` is a
  template. At each start, `realm_setup.py` fills in the address and the first admin from
  `.env`, and with a sample, the sample people. Don't print those passwords in replies, and
  never put one in `realm.json`.
- **The product and the sample are separate.** A blank expert has no pages and one person. The
  five people (maria, jon, sam, rita, ada) and their knowledge live in `samples/support/` and
  load only with `./start.sh sample`, through the real propose, publish and verify steps
  (`sample.py`). Never put sample content or sample people in the product's own code.
- **Keycloak reads `realm.json` only into an empty database.**
- **The default model is a stub.** It files each source as one page and rates everything Low.
  Real ingest needs `RESIDENTEXPERT_MODEL_PROVIDER=anthropic` and a key.
- **Lint's code checks live in `lint.py` and make no model calls.** The AI checks are asked of
  the model in `service.py` and are optional: a model without a `lint` method runs code checks only.
- **People keep personal wikis that use the words wiki, brain, ingest, query, and lint.** This
  product avoids all five in anything a user or an AI client sees, so a client holding both
  can tell them apart. Never use a personal wiki skill (`wiki-ingest`, `wiki-query`, `wiki-lint`)
  in this folder, and never read or write outside it.
- **Each expert is addressed by its team's name.** `RESIDENTEXPERT_TEAM_NAME` (default Support) sets the
  name shown in the web app and the AI client connection name (`support-expert`).
- **The web app has no Propose page.** Proposing is done from an AI client. Do not add one back.
- **Signing in through Keycloak is proven** from the web pages, from the Claude desktop app,
  and from Claude Code in Terminal (2026-12-06). The loop (propose, verify, wait, publish) ran
  live the same day; rejecting has not been tried live yet. See `docs/STATUS.md`.
- **The owner sometimes works in a second Claude session on his own computer.** Before
  overwriting a file there, check it has not changed since you last read it.

## Current focus

Build the page map (a graph of pages and their links in the web app). The next steps after
that are listed in `docs/STATUS.md`.
