# Open questions

What has not been decided, what has not been tested, and what has to be handled before real
data goes in. Decisions already made are in [DECISIONS.md](DECISIONS.md).

Last updated 2026-12-05.

## Decisions still to make

Ordered by how soon they matter.

### Matter before more building

| Question | Notes |
|---|---|
| **Who is the alpha for?** A portfolio or Medium piece, an interview showcase, or the start of a product. | This decides how much of the design to build. A portfolio piece needs perhaps a third of it working. A product start needs most of it. |
| **What is the test material?** Sanitized real exports, an invented company, or public documents. | Ingest, lint, and rating can't be judged without realistic sources. Aim for 20 to 30 varied sources. Real exports need a company to supply them. The research recommended real material where possible, because invented sources hide the conflicts the alpha exists to surface. |
| **Which BU goes first, and which starter template gets written first?** | Support and sales are the candidates. The research favored support: its sources arrive as files, and support teams already follow a method with the same ideas (unvalidated articles that stay usable, trusted people who publish without review). Sales knowledge is more volatile and sensitive. |

### Have workable defaults, so they can wait

| Question | Current default |
|---|---|
| **Can a person edit a compiled page directly?** | Proposed rule: a direct edit is saved as a source and goes through Propose, so the AI doesn't overwrite it. The web pages are read-only for now, so this doesn't come up yet. |
| **Final page types for the first BU, and which are critical.** | The five generic types, with procedure and decision marked critical. |

### Don't matter until later

| Question | Notes |
|---|---|
| **Does adding a custom skill need a second admin's approval?** | The research suggested yes: it costs little and matches the two-person principle. |
| **Is there a company-level admin who can add custom skills for every BU?** | Only relevant once there is more than one BU. |
| **Should the server limit how fast one person can publish, verify, reject, or change settings?** | Parked on 2026-12-05 for later. Raised by the Code Mode research (section 3 of `RESEARCH-NOTES.md`): an AI client can now run a script that calls our tools many times from one approval. Role checks and the audit trail still hold. The idea on the table: a per-minute pacing limit per person (around 10 a minute for publish, reject, and verify; tighter for settings), not a daily cap, because a daily cap would block teams that verify in weekly or monthly batches. Also record which app each action came from (web app or AI client) and every time a limit is hit. Still to decide: the numbers, and whether it is always on or an admin setting. It would not prove a person read each change; only a confirmation step in the web app would. |
| **A single-approver setting** for a team with only one approver. | Planned for later. That person would confirm their own changes in the changes view, recorded as "verified by author," which "verified only" would exclude by default. The audit trail would show who switched it on. |

## Not yet tested

| What | Why it matters | How to test |
|---|---|---|
| **Signing in through Keycloak from the web pages.** | The pages were tested with a stand-in for sign-in. The real exchange with Keycloak has not run. | Open `localhost:8000` and sign in. If it fails, `docker compose logs wiki` shows the reason. |
| **Connecting an AI client with the pre-registered client ID.** | This was the biggest unknown in the design. Some Claude Code versions have had bugs with pre-registered clients. | Follow step 5 in the README. |
| **Whether Keycloak's tokens carry what the server expects:** the wiki's address in the audience, the roles under the wiki client, and a subject. | If any is missing, every call is refused. | The same sign-in test. The wiki log names the missing piece. |
| **Real AI ingest and rating.** | Only the stub model and a scripted test model have run. The prompts in `model.py` are a first draft. | Set `RE_MODEL_PROVIDER=anthropic`, add a key, and propose real sources. |
| **Ingest quality:** does the AI update existing pages instead of creating duplicates? | The whole value of the wiki depends on it. | Needs realistic test material. |

## Before real data goes in

None of these block an alpha on one machine with test data. All of them matter before a real
team's knowledge is loaded.

| Item | Notes |
|---|---|
| **Turn two-factor on.** | It is off in the test realm. In Keycloak: Authentication, then Required actions, set "Configure OTP" as a default action. |
| **Replace Keycloak's built-in database.** | It is for development only. Production needs a real database such as Postgres. |
| **Lock down the host.** | Anyone who can log into the machine running Docker can read the wiki's files and Keycloak's data directly, with no login. |
| **Store secrets properly.** | The model API key, Keycloak's admin password, and its signing keys should not sit in a plain file. |
| **Use HTTPS.** | Needs certificates, even on an internal network. The session cookie is marked secure automatically once the public address is https. |
| **Back up the volumes**, and protect the backups as carefully as the originals. | |
| **Keep Keycloak and the images patched.** | |
| **Check that logs don't hold copies of source documents.** | |
| **Have someone try to break it.** | It is correct as a design and passes its own tests. Most security failures are implementation mistakes, such as a role check missing on one route. |
| **Replace the in-memory web sessions.** | Browser sessions are lost when the server restarts, and would not work across more than one server. |
| **Read limits and read logging.** | In the design, not built. |
| **Legal review of the knowledge map** for any customer in a jurisdiction that regulates staff monitoring. | The feature is off by default. |

## Known open risks

These are accepted, not solved.

- **Poisoned sources can't be ruled out completely.** The protections narrow the path that has
  no human in it. They don't close it.
- **With "review before publishing" off, nothing is checked before it goes live,** including a
  source the instruction scan flagged. Lint flags instruction-like text on the live page afterward, but by then it
  is live.
- **A stolen login with direct publish** can change non-critical pages live with no second
  person.
- **Lint only catches what contradicts something.** A wrong fact that nothing disagrees with
  passes. Spot checks are the only answer to that, and they are optional.
- **The alpha is good for a few hundred pages.** Beyond that it needs search.
- **The MCP sign-in standards are still moving.** The pre-registered client approach avoids the
  experimental parts, but client behavior changes between versions.
