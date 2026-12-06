# Setup: connect your AI and use the skills

This walks through connecting an AI client to ResidentExpert and using each skill. It uses
Claude Code in the Claude desktop app, because that is the client registered in the test setup.

The short version: **you add one thing, the server. The skills come with it.** There is nothing
to install per skill.

## How the pieces fit

| Where | What you do there |
|---|---|
| **Your AI client** | Ask questions, propose sources, and (if you like) review and publish by chat |
| **The web app** (http://localhost:8000) | Read the wiki, track your proposals, work the approval list, verify pages, change settings, read the audit trail |

Proposing is done from the AI client only. The web app has no Propose page.

## Before you start

1. Docker Desktop is running.
2. In the ResidentExpert folder, `.env` exists (copied from `.env.example`, with your own
   admin password).
3. The containers are up: `docker compose up --build`.
4. http://localhost:8000 shows the sign-in page.

## Step 1: Add the server to Claude Code

Claude Code reads a file named `.mcp.json` in the project folder. Create it from the example:

```bash
cd ResidentExpert
cp mcp-config-example.json .mcp.json
```

The file tells Claude Code three things: the server's address (`http://localhost:8000/mcp`),
the app name Keycloak knows it by (`claude-code`), and the port the sign-in comes back on
(`9876`). Leave all three as they are. Keycloak refuses a sign-in from any other app name or
port.

## Step 2: Open a session in the folder

1. Open the Claude desktop app and go to the **Code** tab.
2. Start a **Local** session and pick the ResidentExpert folder.
3. Claude Code asks whether to use the `resident-expert` server. Approve it.

It has to be a Local session. The server runs on your machine, so a cloud session or the
Connectors page on claude.ai can't reach it.

## Step 3: Sign in

1. In the session, type `/mcp`.
2. Choose `resident-expert`, then authenticate.
3. Your browser opens the Keycloak sign-in page. Sign in as a test user, for example **maria**.
   The test users and their groups are listed in the README.
4. The browser says you can close the tab. Back in Claude Code the server shows as connected.

Check it worked. Ask:

> Use resident-expert to tell me who I am.

It should answer with the user name and their roles.

## Step 4: The skills

The six core skills are built into the server and arrive when you connect. What a person can
use depends on their group in Keycloak. The server checks this on every call, so asking for
something outside your role gets a refusal, not a workaround.

| Skill | Who | Say something like | Tools behind it |
|---|---|---|---|
| **Query** | Everyone | "What does the wiki say about refunds? Verified pages only." | `wiki_index`, `list_pages`, `read_page` |
| **Propose** | Contributors and up | "Propose this to the wiki, titled 'Tuesday support sync':" then paste the notes | `propose`, `my_proposals`, `withdraw` |
| **Ingest** | Nobody directly | Runs on the server inside Propose. It drafts the page changes. | none |
| **Review** | Approvers | "Show me the approval list." "Show me proposal 3." "What is unverified?" | `approval_list`, `review`, `unverified_list` |
| **Publish / Reject** | Approvers | "Publish proposal 3." "Reject proposal 3: the figure is wrong." "Verify concept/refunds.md." | `publish`, `reject`, `verify` |
| **Lint** | Runs by itself; approvers and admins read the results | "What has lint found?" "Run deep lint now." "Dismiss finding 4: it is meant to stand alone." | `lint_findings`, `run_lint`, `dismiss_finding` |

Admins also get `get_settings`, `update_setting`, and `audit_trail`. Approvers and admins get
`run_log`, which shows when ingest and lint last ran. Everyone gets `whoami`.

Approvers can do reviews by chat or in the web app. The web app is better for anything long,
because it shows the changes beside the source.

## Step 5: Run the whole loop

1. **Propose as maria.** In Claude Code, signed in as maria:

   > Propose this to the wiki, titled "Tuesday support sync": We agreed that priority tickets
   > get a first reply within two hours.

   The answer says whether it went live as unverified or is waiting for approval, and why.
2. **Verify as jon.** In the browser, open http://localhost:8000, sign in as **jon**, open
   **Unverified**, read the page, and click Verify.
3. **Tighten the review level as ada.** Sign out, sign in as **ada**, open **Settings**, and
   set the review level to Cautious.
4. **Propose again as maria** from Claude Code. This time it waits.
5. **Approve as jon.** In the web app, open the **Approval list**, read the changes beside the
   source, and publish or reject.
6. **Check as maria.** In the web app under **My proposals**, or ask Claude Code "What happened
   to my proposals?"

With the default settings the server uses a stand-in model that files each source as one page
and rates everything Low. For real drafting and rating, set `RE_MODEL_PROVIDER=anthropic` and
`ANTHROPIC_API_KEY` in `.env` and restart.

## Switching users in Claude Code

1. Sign out of Keycloak in the browser first. The web app's **Sign out** does this. Otherwise
   Keycloak signs you straight back in as the same person.
2. In Claude Code, type `/mcp`, choose `resident-expert`, clear its sign-in, and authenticate
   again as the other user.

## Custom skills

Not built yet. The design is that an admin packages a workflow (for example a standard way to
draft customer replies) and the server shares it with the BU. Until then, a personal workflow
needs nothing extra: ask your AI client to read from the wiki and combine it with your other
tools.

## If something goes wrong

| What you see | Likely cause | Fix |
|---|---|---|
| `/mcp` is not recognized | It was typed in Terminal or a cloud chat | Type it inside a Local session in the Code tab |
| `resident-expert` isn't listed | `.mcp.json` is missing, or the session is in another folder | Create the file (step 1) and start the session in the ResidentExpert folder |
| The browser shows a Keycloak error about the redirect or client | The app name or port in `.mcp.json` was changed | Copy the example file again |
| Signed in, but every request is refused | The token was not accepted | Run `docker compose logs wiki` and look for `token refused` |
| "You don't have permission" | The user's group doesn't allow it | Add them to the right group in Keycloak, then sign in again |
| Test users or groups look out of date | Keycloak only loads `realm.json` into an empty database | `docker compose down -v`, then `docker compose up --build` |

Sign-in through Keycloak has not been run end to end yet. If it fails in a way this table
doesn't cover, the two log commands to start with are `docker compose logs wiki` and
`docker compose logs keycloak`.
