# Decisions

Every decision made for ResidentExpert so far, with the reason, and the options that were
turned down. All of these were made on 2026-12-05. The full design they add up to is in
[ResidentExpert-Alpha-Design.md](ResidentExpert-Alpha-Design.md). Questions still open are in
[OPEN-QUESTIONS.md](OPEN-QUESTIONS.md).

When a decision here and the design doc disagree, this file is wrong and should be fixed: the
design doc is the source of truth for the design.

## 1. What this is

| Decision | Why |
|---|---|
| **ABOM is the framework; ResidentExpert is the proof.** | ABOM (Agentic Business Operating Model) describes how a business runs with people and agents under the same rules. ResidentExpert is the working build that shows it for one business unit (BU). |
| **ResidentExpert is the subject matter expert brain of a BU.** | Every team has one person who knows how everything works. This is that person as a governed system. The name came from that idea. |
| **Start with one BU.** | Multiple BUs and a company-wide main wiki are designed around but not built. |
| **Keep the design generic.** No BU-specific logic in code. | What differs per BU lives in a BU starter template (see section 6), which is content, not code. |
| **The "agentic" part happens in each person's own AI client.** | A person's agent reads from the brain and combines it with their other tools (for example answering email). It acts under that person's login and role. The wiki doesn't know or control what an answer is used for. |
| **Built agents are allowed, but are not part of the core product.** | A BU can deploy an agent that runs on a schedule (a weekly slide deck, a weekly check of documentation against the wiki). Each gets its own login with the reader or contributor role only. It can never approve, verify, or publish directly. Its proposals are labeled, rate-limited, and never count as independent agreement. |
| **The web pages do not answer questions. They are for browsing, proposing, and approving.** | If a BU's page answered questions, people would treat one BU as the whole truth. A person's own AI can connect to several BU wikis and check them against each other. |

**Turned down:** naming a single flagship agent as part of the alpha; calling the alpha an
"operating model" on its own (the research found that overclaims; the framing above replaced it).

## 2. Architecture

| Decision | Why |
|---|---|
| **No LangGraph or other agent orchestration framework.** | Not needed. The governed workflow is plain server code plus git. |
| **The write path runs on the server's own model; the read path runs on the person's AI client.** | If many different AIs wrote to the wiki, pages would be inconsistent, duplicates would return, quality would depend on each person's tool, and a proposer's client could steer the result. Query only reads, so differences there are harmless. |
| **The MCP server and the wiki server are the same thing.** | One container holds the tools, the web pages, ingest, rating, lint, the git repository, and the SQLite state store. |
| **Every core skill is delivered as a tool.** | Tools are the one mechanism every connecting AI client supports. Packaged prompts and skills are not supported evenly. |
| **The server enforces permissions on every call.** | Nothing relies on an AI client to hide or restrict anything. |
| **One model API key for the whole company.** | The server pays for ingest, rating, and lint. No per-BU accounts. Individual AI seats are optional. |
| **The model endpoint is configurable.** | Ingest sends source content to a model provider, so a customer must be able to choose a provider under their own terms. |
| **Three containers for the alpha: the wiki server, Keycloak, and Caddy for HTTPS** (two until 2026-12-06, when HTTPS was added). A fourth runs for a moment at each start to write Keycloak's setup. | Keycloak uses its built-in database, which is for development only. Production adds a third container with a real database for Keycloak. |
| **Docker Compose for the alpha; Kubernetes later. Same images on-prem or in a customer's cloud.** | |
| **Private mode is the default.** Reachable from this machine or an internal network only. | The compiled wiki is a concentrated copy of a BU's knowledge, so it is a high-value target. Restricted mode (adds an AI vendor's IP ranges) and Public mode are later, opt-in choices. |

**Turned down:** a thin server where each person's AI client does the ingesting; three
containers for the alpha; one container with login code built in (would lose two-factor, the
admin console, and the path to a customer's own identity provider).

## 3. Wiki structure and scale

| Decision | Why |
|---|---|
| **Pages in git are the source of truth. Any search or graph index is derived from them and can be rebuilt.** | This lets retrieval be added or swapped later behind the same skills without changing governance. Retrieval must sit over the pages, never replace them: the gate, the unverified status, and the changes view all depend on pages. |
| **Folders by page type, not topic.** Default types: entity, concept, procedure, decision, source. | A page's type rarely changes; topics overlap. One obvious place per page reduces misfiling and duplicates. Topics go in the page header. |
| **One level deep.** A folder gets sub-folders only past roughly 100 to 150 pages. | |
| **Every page has a header block.** The AI writes title, description, topics, aliases, and the body. Code writes id, status, critical, sources, last_verified, and updated. | Governance must never depend on what the AI produced. Code-owned fields are how the unverified label survives rewrites. |
| **Indexes and the log are built by code**, never by the AI. | They can't go stale, and they are never part of a proposal, so two waiting proposals never conflict over them. |
| **No search in the alpha.** The alpha is good for a few hundred pages. | At 20 to 30 sources the index covers everything. |
| **Scaling order when the wiki grows:** keyword search, then meaning-based search, then graph features. | Each step only when real use shows a need. |
| **A page's type decides whether it is critical, so misfiling is guarded.** Hard rules look at content wherever a page is filed; changing a page's type always needs a second person; lint checks that a page fits its type. | Otherwise the AI's choice of folder would decide whether a change gets the two-person check. |

**Research note:** studies found folders mainly make navigation cheaper, not more accurate.
Accuracy comes from the compiled pages, links, and indexes. See
[RESEARCH-NOTES.md](RESEARCH-NOTES.md).

**Turned down:** topic folders; a single flat folder (kept as a fallback idea); building
search now; a full database or graph layer for the alpha.

## 4. Identity and security

| Decision | Why |
|---|---|
| **Keycloak for logins, roles, and two-factor.** | Standard OIDC, so a customer can swap in Okta or Entra later. |
| **People get roles through Keycloak groups, not one by one.** Five groups: Readers (the default for new users), Contributors, Approvers, Senior approvers, Admins. | Keycloak's recommended practice. Adding a person is "join a group", and it maps onto the groups a company directory already has. The server still reads only roles from the token. |
| **Each BU has its own ResidentExpert: its own Keycloak realm, signing keys, users, groups, server and pages.** No shared realm with per-BU subgroups. | A token for one BU is useless at another: different signing key, different audience. For the alpha, realms can share one Keycloak server; a Keycloak per BU is a customer choice. |
| **The server tells AI clients to ask for one sign-in scope, `openid`.** It is published in the server's sign-in details and also set in the example connection file. | A precaution added on 2026-12-06. When a server names no scope, an AI client may ask for every scope Keycloak advertises, and Keycloak refuses some of them for this client. This was first recorded as the cause of the failed sign-in from Claude Code. That was wrong: the real cause was the stay-signed-in role in the next row. The setting is kept because it is harmless and narrows what a client asks for. |
| **An AI client may stay signed in, within limits: a day without use, a week at most.** Every group carries Keycloak's `offline_access` role, and the realm caps those sessions. | Found on 2026-12-06 at the first real sign-in from Claude Code. It asks Keycloak for a stay-signed-in token whenever Keycloak offers one, and Keycloak refused with "Offline tokens not allowed for the user or client," because users brought in by the setup file don't get that role by default. Refusing outright would mean no AI client can connect; unlimited would leave long-lived tokens on laptops. An admin can end any session in Keycloak. |
| **The expert runs on HTTPS even on one machine.** A third container (Caddy) serves it at `https://localhost` with a certificate authority it makes itself, kept in `caddy/data`. Each machine trusts it once. | Found on 2026-12-06: the Claude desktop app builds the sign-in address and then will not open it when it is plain `http`. With HTTPS the app connects. The owner decided people connect through the app, not Terminal, so the default setup has to work with it. The cost is one trust step per machine. Uses no experimental Keycloak features. |
| **One way to run it. No separate private mode.** Every installation names its address (`RESIDENTEXPERT_HOST_NAME`) and sets its own passwords in `.env`, and nothing starts without them. Trying it on one laptop is the same setup with the address `localhost`. Caddy answers on ports 443 and 8443 to whoever can reach the machine by that name. Keycloak's admin console and its API stay on the machine itself. | Decided by the owner on 2026-12-06 and built the same night. ResidentExpert is for organizations, who run it on a server people reach over a network, so that is the only shape it has. A separate private mode and network mode existed for a few hours that evening and were mixed up on the first try, which left sign-in broken. This is not the "Private mode" of section 2, which is about staying off the public internet; that still holds. |
| **There are no people and no passwords in the repository.** `keycloak/realm.json` is a template. At each start a small step fills in the address and the first admin from `.env`. | The repository is public. A password in it is known to everyone, so it could never be allowed on a network. With none in it, there is nothing to forget to change. |
| **The product starts blank. The sample is separate and chosen at start.** `./start.sh` gives a blank expert with one person, the first admin named in `.env`, who is an admin and an approver. `./start.sh sample` adds a sample pack: five made-up people and a team's written knowledge. The pack lives in `samples/`, apart from the product's code. | Decided by the owner on 2026-12-06. The five people and their pages were mixed into the product, which made no sense for a real organization, while a blank expert shows a newcomer nothing. Keeping them apart serves both. The first admin is also an approver so a new installation is usable before a second person is added; the two-person rule still applies to them. |
| **A sample pack loads through the real steps, from pages written in advance.** Each source is proposed, checked, rated, and then published, rejected or verified by the sample people, with a stand-in for the AI model that hands back the pack's pages. | Written pages need no API key and load the same way every time. Going through the real steps makes the audit trail, run log and Review page a true record, and exercises the same code real use does. Turned down: copying finished pages straight in (no history, and a second code path), and having the AI write the pages at load time (costs a key and differs every run). A pack loads only into an empty expert, and stops with a message if any step turns out differently from what it expects. |
| **No experimental Keycloak features.** | Keycloak's support for client ID metadata documents and resource indicators is still experimental in 26.8. Security has to be tight even for an alpha. |
| **Each AI client is registered in Keycloak by an admin, once.** Self-registration by apps is off. | Only approved apps can start a login. Uses stable features only. |
| **An audience mapper ties every token to this wiki.** The server refuses tokens not issued for it. | The stable replacement for resource indicators. |
| **Tokens are short-lived (5 minutes) and checked on every call.** | Signature, issuer, expiry, and audience. |
| **Personal access tokens are a fallback only**, for a client that can't use a pre-registered ID. | A pasted long-lived secret is weaker than a login flow. |
| **Two-factor login is part of the design.** | It is switched off in the test realm to make first runs easier. See [STATUS.md](STATUS.md). |
| **Per-BU wikis limit the damage of a stolen login.** Read access is all-or-nothing per wiki. | Compiled pages blend sources, so page-level restrictions could leak restricted facts. The BU wiki is the access boundary. |
| **Git stays inside the deployment**, not on an outside git host. | An outside host would be a second copy of all the knowledge with its own access rules. |
| **No bulk export tool.** Read limits and read logging are planned. | |
| **Sanitized data in the alpha**, not live company knowledge. | |

**Turned down:** Keycloak's experimental flags; dynamic client registration (stable in
Keycloak, deprecated in the MCP spec); a hosted auth service; exposing the server to the
internet for the alpha.

## 5. Roles

| Role | Can do |
|---|---|
| Reader | Query and browse |
| Contributor | Reader, plus propose |
| Approver | Contributor, plus review, publish, reject, verify, answer spot checks |
| Approver with direct publish | Approver, plus their own non-critical changes go live without waiting |
| Admin | Settings, the rubric, critical page types, roles, built-agent logins, custom skills |

| Decision | Why |
|---|---|
| **Two-person rule:** for a held proposal, the approver can never be the proposer. | |
| **Nobody can verify a page whose unverified changes are their own.** | Otherwise a senior person could publish directly and then click verify, making the label meaningless. |
| **Direct publish is a permission an admin grants to individual approvers.** | Being trusted to review others is not always the same as being trusted to publish unreviewed. |
| **A direct-published change leaves the page unverified.** | Nobody has checked what the AI wrote. Direct publish is about speed, not skipping the second look. |
| **Three things are always held, even for direct publish:** critical page types, an instruction scan hit, and a page type change. | These are where one person's mistake, or a stolen login, costs the most. |
| **Every wiki needs at least two approvers.** The dashboard warns when there are fewer. The second person doesn't need direct publish. | Keeps the two-person rule honest. An admin can grant the approver role temporarily when someone is away. |
| **The server's own account can never approve or verify.** | |

**Turned down:** a topic-owner role and routing proposals to owners; counting direct publish
as verified.

## 6. The governed loop

**The flow:** propose → ingest → check and rate → hold or publish → verify.

| Decision | Why |
|---|---|
| **Six core skills, locked:** ingest, query, lint, propose, review, publish/reject. Nobody can edit them, including admins. They change only through a developer release. | A fixed core keeps "one codebase, many wikis" true. |
| **Custom skills sit on top.** An admin can add them for their BU. They can't change a core skill and can't bypass the gate. | Notifications and sharing to other wikis are examples of custom skills, not core. |
| **Users never see "ingest" in everyday screens.** They propose; the server ingests behind it. The About and Setup pages are the exception: they name all six skills, including ingest and both lint modes, because they explain how the system works. | In Karpathy's pattern ingest means "goes into the wiki." Here it is split: ingest is the AI drafting, publish is the change going live. |
| **The proposer gets feedback straight away:** which pages change, any rules that fired, the rating, and whether it is held. | The cheapest place to catch a mistake. |
| **"Review before publishing" is the master switch.** Off means nothing is held, with no exceptions. | A switch should do what its label says. Rules, ratings, and the instruction scan still run and are recorded. |
| **The review level is a slider that only matters when the switch is on:** Cautious (hold everything), Balanced (hold Medium and High), Flexible (hold High only). Balanced is the default. | It decides how much is verified before going live and how much after. |
| **Starting a wiki: switch off, load the sources, run a deep lint, then switch on.** | Loading under a normal review level would bury the approvers. |
| **Hard rules are plain code.** Critical page type, more than N pages touched, existing text removed, an existing figure changed, a page type change, a watch word. | They give the same answer every time and a source document cannot argue with them. |
| **Hard rules are extracted once from the admin's rubric prompt when it is saved**, shown back for confirmation, then enforced by code. | One prompt for the admin, but rules that behave the same every time. (Not built yet; rules are set directly for now.) |
| **Ratings are Low, Medium, or High, with a one-line reason.** | A 0 to 100 score is too fine a scale; nobody can tell 67 from 74. |
| **The rater sees only the before-and-after of the pages, never the source.** | Hidden instructions in a source can't reach it. |
| **Rate-twice is an admin toggle, off by default.** When on, the higher rating wins. | AI ratings can vary between runs; it costs tokens. |
| **If rating fails, the change is held.** | Fail closed. |
| **BU starter templates carry four things:** the rubric prompt, the page types, which types are critical, and the watch words. | A new BU gets a working setup in one step. The admin still confirms the hard rules. |
| **Processing handles one change at a time**, each against the wiki as it stands. | The standard merge-queue pattern. Changes never collide. |
| **Up-to-date check before publishing.** If a page changed after a proposal was drafted, the server redrafts it. If the result differs, it goes back to the approver marked "changed since your review." | An approval only counts for what was actually reviewed. |
| **No long-lived git branch per proposal.** A waiting proposal is stored as its source plus its proposed changes. | Every proposal would otherwise conflict over shared files. |

**Turned down:** a 0 to 100 score; a fourth "Open" review level (too much unreviewed
information as an ongoing setting; the master switch replaced it); a separate "initial load"
action (the switch replaced it); keeping instruction-scan holds when the switch is off;
starting on Cautious by default; locking pages while a proposal is pending.

## 7. Verified and unverified

| Decision | Why |
|---|---|
| **Changes that aren't held go live with an unverified label.** | Get knowledge in, label it, clean up after. |
| **Status is tracked per page, by code.** A page is unverified if any unverified change touched it, until an approver verifies the page. | Per-sentence tracking would depend on the AI preserving markup perfectly. Page-level is coarse but can be guaranteed. |
| **Using unverified content is the user's choice.** Query returns everything labeled, with a "verified only" option. | The stricter setting suits workflows where a mistake reaches a customer. |
| **Passing lint is not verification.** Only a person verifies. | Lint checks consistency, not truth. |

## 8. Lint

| Decision | Why |
|---|---|
| **One lint skill, two modes.** Quick lint runs on the changed pages and their neighbors after each publish. Deep lint runs on the whole wiki on a schedule. | Quick lint shortens the time a bad change is live. Deep lint catches slow problems. |
| **Maintenance checks are part of lint**, not separate skills: stale content, contradictions, duplicates, gaps. | |
| **Mechanical fixes apply automatically. Content fixes always need an approver.** | A content fix is a change written by the AI with no human proposer. |
| **Deep lint manages the unverified pile.** It ranks unverified pages by use, age, and lint findings, and flags unused ones. | No separate process needed; the ranked list is the agenda for a review session. |

Lint is designed but not built yet.

## 9. Poisoned sources

A source can carry hidden instructions aimed at the AI. Five protections, four always on:

1. Hard rules are code.
2. The rater never sees the source.
3. An instruction scan flags hidden text and phrases addressed to an AI.
4. The approver sees the source beside the changes view.
5. Two-stage ingest (extract facts, then write pages from the facts only). **An admin setting,
   off by default**, because it roughly doubles ingest cost.

No known defense stops every case. This is recorded as an open risk, not a solved problem.

## 10. Measuring and optional features

| Decision | Why |
|---|---|
| **Four numbers on the health dashboard:** missed, over-gated, noisy rules, waiting time. | The admin needs a way to tell whether the gate is set right. They come free from records already kept. |
| **Preview a prompt edit** against recent proposals before saving. | |
| **Spot checks are an admin setting, off by default.** A weekly random sample of changes that went live without a second person, reviewed blind by someone other than the proposer. | The only check on a wrong fact that nothing contradicts. |
| **The knowledge map is admin-only, optional, and off by default. No per-person view.** | Uneven contribution is expected and set by role. Some jurisdictions (Germany, for example) regulate any tool that could monitor staff. |

All four are designed but not built yet.

## 11. Naming

**Business terms everywhere a user can see them, with the engineering term noted once for the
builders.** One name per thing. The full glossary, including how each term maps to git, is
section 15 of the design doc.

| Use | Not |
|---|---|
| Propose | Submit |
| Processing | Merge queue |
| Review (the page) | Approval list, unverified list, to check, pending queue, review queue |
| Waiting, live (a proposal's status) | Held, pending, approved, published (as a status) |
| Verified, unverified (a live page's status) | Approved, draft |
| Publish (only the approver's action) | Approve |
| Skip the wait | Direct publish |
| Changes view | Diff |
| Up-to-date check | Freshness check |
| Review before publishing | Hold on / hold off |
| Review level | Slider, gate setting |
| Held, holding tank | (kept in the design doc only; users see "waiting") |
| Share (BU to main wiki, later) | Promote |

**One word per idea, and one list for approvers (2026-12-06).** After running the loop live,
the owner found the words confusing: approval list, unverified, published, held, and review
were all in use, and "Approval list" and "Unverified" sat side by side in an approver's menu
like two different jobs. Two ideas sit underneath, and each now has one set of words:

- **Is it live?** A proposal is *waiting*, *live*, *rejected*, or *withdrawn*. "Published" is
  no longer a status, because it meant both "a person approved it" and "it went live on its
  own".
- **Has a second person checked it?** A live page is *verified* or *unverified*. Verified
  always means a second person has read it; no setting makes a change verified on its own.

Every change gets a second person once, before it goes live (publish or reject) or after
(verify). The review level decides which, so an approver's two lists were one job at two
moments. They are now one page, **Review**, in two sections: *Waiting to go live* and *Live,
unverified*. **Publish** is only the approver's action on a waiting change. **Direct publish**
is called **skip the wait** where people see it, so it no longer shares a word with that
action. The store keeps its own values (`held`, `published`), the tools keep their names
(`approval_list`, `unverified_list`), and the old web addresses open Review; only the words
people and AI clients see changed. The page was first called "To check" and renamed **Review** the
same day, at the owner's request, so it matches the settings that drive it (review before
publishing, review level) and the Review skill.

## 12. Build choices

These were made while building, not in the design discussion.

| Choice | Why |
|---|---|
| **Python**, with the official MCP library. | It is what the project owner works in. |
| **A stub model is the default.** It files each source as one page and rates everything Low. | The governed loop can be tried with no API key. Set `RESIDENTEXPERT_MODEL_PROVIDER=anthropic` and add a key for real ingest. |
| **The web app is React**, with Vite, TypeScript, and Tailwind CSS, the same stack as the owner's DockMaster project. | The owner's standing choice: any front end is built with React. A first version rendered pages on the server; it was replaced the same day. |
| **The web app has no Propose page, and the web API has no propose route.** Proposing is done from a person's AI client. Contributors still see "My proposals" in the web app. | The web app was designed for approvals, browsing, settings, and governance views. A Propose page was added during the build for testing and then removed at the owner's request. The web app has an **About** page that explains what ResidentExpert is and credits Karpathy's LLM Wiki gist, an **About ABOM** page that explains the framework, and a **Setup** page, open to every role, that shows how to connect a client and use each skill; `docs/SETUP.md` is the fuller version for whoever runs the server. |
| **A report page shows how many tokens the server's own model has used.** Counts come from the provider's reply to each call and are grouped by period, by job (finding related pages, writing page changes, rating, health check), and by day. Tokens only, no cost in money. What people spend in their own AI clients is not counted. | The owner asked for it once the real model was about to be switched on. Prices change and differ by model, so the page reports tokens and leaves the arithmetic to whoever holds the bill. Client-side use is on each person's own plan and the server never sees it. |
| **A run log records every time the server runs a skill by itself.** Each ingest run is written with its time, what set it off (a proposal, or the up-to-date check), who, the model, the result, and how long it took. Failed runs are logged too. Lint runs will go in the same log, by mode, once lint is built. Approvers and admins can read it in the web app. | The audit trail records what people did. This records what the server did, so "when did this last run?" has an answer. |
| **The six skills are propose, ask, health check, review, publish, and reject.** "Query" is shown as "ask." Ingest is the step behind propose, not a skill users call. | The owner's call on 2026-12-06. It replaces the earlier list (ingest, query, lint, propose, review, publish/reject). |
| **The product never shows users or AI clients the words wiki, brain, ingest, query, or lint.** The menu says "Pages." The engineering words stay in code and the glossary. | People keep personal wikis built on Karpathy's pattern that use exactly those words. The owner's own collided with this one in a single AI client. Different words mean a client holding both always knows which is meant. |
| **Each expert is addressed by its team's name:** "ask Support," "propose this to Support." A setting, `RESIDENTEXPERT_TEAM_NAME`, names the team; the AI client connection is that name plus `-expert`. The test setup is Support. | It reads the way people talk about colleagues, and it scales to an expert per BU with no extra naming. The team name is a setting, so no BU is written into the code. |
| **The About page maps Karpathy's commands to ours:** ingest to propose, query to ask, lint to health check, plus what is new (review, publish, reject). | So someone who knows his pattern, or keeps a personal wiki on it, can see what works where. |
| **Personal brains sit beside ResidentExpert and are never part of it.** Propose is the only way in; the server's instructions to an AI client say it is separate from the user's personal notes. | Section 16 of the design doc. |
| **Users see lint as the "health check," with a "quick health check" and a "full health check."** "Lint" stays the engineering word in code, file names, setting keys, and the glossary. The AI tools are named `health_check_findings` and `run_health_check`. | The owner disliked "lint" most of the team-facing verbs. "Health" was already in the design ("health dashboard"), it fits an expert getting a check-up, and it doesn't claim the check proves anything true. Words turned down: audit, review, verify, scan, and spot check are taken; fact-check overclaims; cross-check, tidy, upkeep, and tune-up fit less well. |
| **How often deep lint runs is an admin setting:** off, daily, weekly (the default), or monthly. Quick lint is a separate on/off setting, on by default. | The owner's call: the schedule is just a setting. The server checks every ten minutes whether a run is due, so a change needs no restart. |
| **Lint was built in two halves.** The code checks are built and tested. The AI checks run only when a real model is switched on and are marked untested. | The code checks need no model and no test material. The AI checks can't be judged until they run on realistic sources. |
| **Lint repairs only one thing by itself:** a link whose page moved, and only when exactly one page has that file name. | It changes where a link points, never what the wiki says, and it can't guess wrong. |
| **A lint finding closes by itself** when a later run no longer sees the problem. An approver can mark one "not a problem" with a reason, and it stays dismissed. | Approvers shouldn't have to tick off fixed problems, or see the same accepted one every week. |
| **Lint findings never change a page's status.** A page with no findings is still unverified. | Lint checks consistency, not truth. |
| **The web app talks to the server through a JSON API under `/api`**, and the server serves the built app. | Still one container. The API calls the same `WikiService` methods as the AI tools, so the same role checks apply. |
| **Fonts are bundled with the app**, not loaded from the internet. | The server is meant to run on a private network. |
| **Markdown is rendered in the browser with raw HTML switched off.** | Page content comes from sources and from the AI, so it must stay inert. |
| **Browser sign-in keeps the token on the server** and gives the browser only a random session cookie. Requests that change something must also carry a per-session token. | The login token never reaches page scripts. |
| **Ports:** the expert on 443 and Keycloak sign-in on 8443, both HTTPS through Caddy; Keycloak's admin console on 8080; AI client callback 9876. Port 8000 is the server itself, kept for front-end development. | |
| **Core logic is in `service.py` and has no dependency on MCP or the web.** | It can be tested directly, and both front ends call the same role checks. |
