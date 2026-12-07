# Setup: connect your AI and use the skills

This walks through connecting an AI client to ResidentExpert and using each skill. It uses
the Code tab of the Claude desktop app. Claude Code in Terminal works the same way and is noted
where it differs.

The short version: **you add one thing, the server. The skills come with it.** There is nothing
to install per skill.

## How the pieces fit

| Where | What you do there |
|---|---|
| **Your AI client** | Ask questions, propose sources, and (if you like) review and publish by chat |
| **The web app** (`https://<your name>`, the name in `RESIDENTEXPERT_HOST_NAME`) | Read the pages, track your proposals, check each other's changes under **Review** (publish or reject what is waiting, verify what went live unverified), change settings, read the audit trail |

Proposing is done from the AI client only. The web app has no Propose page.

## Before you start

1. Docker Desktop is running.
2. In the ResidentExpert folder, `.env` exists with its three required lines filled in (see the
   README).
3. It is running: `./start.sh`, and the terminal has printed "ResidentExpert is ready."
4. Your machine trusts the certificate (step 3 in the README). The Claude app needs this.
5. `https://<your name>` shows the sign-in page, with no certificate warning.

This guide writes the address as `https://localhost`. If your `RESIDENTEXPERT_HOST_NAME` is something else,
use that name wherever `localhost` appears.

## Step 1: Add the server to Claude Code

Claude Code reads a file named `.mcp.json` in the folder you work in. The easiest way to get
the right text: sign in to the web app, open **Setup**, and copy the connection text shown
there. It already has your address in it. Save it as `.mcp.json`.

If your address is `localhost`, this does the same:

```bash
cd ResidentExpert
cp mcp-config-example.json .mcp.json
```

The connection in that file is named `support-expert`: the team's name plus `-expert`. The
team name comes from `RESIDENTEXPERT_TEAM_NAME` in `.env` (Support by default). If you change the team
name, rename the connection in `.mcp.json` to match.

The file tells Claude Code four things: the server's address (`https://localhost/mcp`),
the app name Keycloak knows it by (`claude-code`), the port the sign-in comes back on
(`9876`), and the one permission to ask for at sign-in (`openid`). Leave all four as they are.
Keycloak refuses a sign-in from any other app name or port.

## Step 2: Open a session in the folder

1. Open the Claude desktop app and go to the **Code** tab.
2. Start a new **Local** session and pick the ResidentExpert folder.
3. Claude Code asks whether to use the `support-expert` server it found in `.mcp.json`. Approve
   it. This is asked once per folder, and again if the address in the file changes.

It has to be a Local session on a machine that can reach the expert. A cloud session or the
Connectors page on claude.ai can't reach it. A session reads `.mcp.json` when it starts, so
after changing the file, start a new session.

In Terminal the same thing is: `cd ResidentExpert`, then `claude`, then approve.

## Step 3: Sign in

1. Click **Connect** on the `support-expert` card, or type `/mcp` in the message box and choose
   `support-expert`.
2. Your browser opens the Keycloak sign-in page. Sign in as one of the sample people, for example
   **maria**. They are listed in the README, and they all use the password on your
   `RESIDENTEXPERT_SAMPLE_PASSWORD` line in `.env`.
3. The browser says you can close the tab. Back in the session the server shows as connected.

Claude itself cannot start the sign-in. If you ask it to connect, it will tell you to do the
step above.

Use Chrome or Safari for this. The browser pane inside the Claude desktop app cannot finish the
sign-in.

Check it worked. Ask:

> Ask Support who I am.

It should answer with the user name and their roles.

## Step 4: The skills

The six skills are built into the server and arrive when you connect. You address them to the
team by name ("ask Support," "propose this to Support"), which keeps this expert apart from any
personal notes or personal wiki in the same AI client. What a person can
use depends on their group in Keycloak. The server checks this on every call, so asking for
something outside your role gets a refusal, not a workaround.

| Skill | Who | Say something like | Tools behind it |
|---|---|---|---|
| **Propose** | Contributors and up | "Propose this to Support, titled 'Tuesday sync':" then paste the notes | `propose`, `my_proposals`, `withdraw` |
| **Ask** | Everyone | "Ask Support how refunds work. Verified pages only." | `page_index`, `list_pages`, `read_page` |
| **Review** | Approvers | "What is waiting to go live?" "Show me proposal 3." "What is unverified?" | `approval_list`, `review`, `unverified_list` |
| **Publish** | Approvers | "Publish proposal 3." "Verify Support's refunds page." | `publish`, `verify` |
| **Reject** | Approvers | "Reject proposal 3: the figure is wrong." | `reject` |
| **Health check** | Runs by itself; approvers and admins read the results | "What did the last health check find?" "Run a full health check now." "Dismiss finding 4: it is meant to stand alone." | `health_check_findings`, `run_health_check`, `dismiss_finding` |

Behind Propose, the server runs **ingest**: its AI drafts the page changes. Nobody calls it
directly.

Admins also get `get_settings`, `update_setting`, and `audit_trail`. Approvers and admins get
`run_log`, which shows when ingest and the health check last ran. Everyone gets `whoami`.

Approvers can do reviews by chat or in the web app. The web app is better for anything long,
because it shows the changes beside the source.

## Step 5: Run the whole loop

1. **Propose as maria.** In Claude Code, signed in as maria:

   > Propose this to Support, titled "Tuesday sync": We agreed that priority tickets
   > get a first reply within two hours.

   The answer says whether it is live and unverified, or waiting to go live, and why.
2. **Verify as jon.** In the browser, open https://localhost, sign in as **jon**, open
   **Review**, find the page under *Live, unverified*, read it, and click Verify.
3. **Tighten the review level as ada.** Sign out, sign in as **ada**, open **Settings**, and
   set the review level to Cautious.
4. **Propose again as maria** from Claude Code. This time it waits.
5. **Publish as jon.** In the web app, open **Review**, choose the proposal under *Waiting to go
   live*, read the changes beside the source, and publish or reject.
6. **Check as maria.** In the web app under **My proposals**, or ask Claude Code "What happened
   to my proposals?" Each one is waiting, live (verified or unverified), rejected, or withdrawn.

With the default settings the server uses a stand-in model that files each source as one page
and rates everything Low. For real drafting and rating, set `RESIDENTEXPERT_MODEL_PROVIDER=anthropic` and
`ANTHROPIC_API_KEY` in `.env` and restart.

## Switching users in Claude Code

1. Sign out of Keycloak in the browser first. The web app's **Sign out** does this. Otherwise
   Keycloak signs you straight back in as the same person.
2. In Claude Code, type `/mcp`, choose `support-expert`, clear its sign-in, and authenticate
   again as the other user.

## Custom skills

Not built yet. The design is that an admin packages a workflow (for example a standard way to
draft customer replies) and the server shares it with the BU. Until then, a personal workflow
needs nothing extra: ask your AI client to ask Support and combine the answer with your other
tools.

## If something goes wrong

| What you see | Likely cause | Fix |
|---|---|---|
| `/mcp` is not recognized | It was typed at the plain Terminal prompt or in a cloud chat | Type it inside a Local session in the Code tab, or after running `claude` in Terminal |
| `support-expert` isn't listed | `.mcp.json` is missing, or the session was started in another folder | Create the file (step 1) and start a session in the ResidentExpert folder |
| "awaiting approval" | The connection from `.mcp.json` has not been approved in this folder | Start a new session in the folder and approve the server when asked |
| The app shows "Couldn't sign in" and no browser opens | The address in `.mcp.json` is plain `http`, or is not this expert's address. The app will not open a plain-`http` sign-in page | Copy the connection text from the web app's Setup page into `.mcp.json` again and start a new session |
| The app still uses an old address after you changed `.mcp.json` | The session was started before the change | Start a new session |
| The browser warns that the connection is not private, or the app cannot connect at all | This machine does not trust the certificate yet | Step 3 in the README, then quit and reopen the browser and the Claude app |
| Docker says port 443 is already in use | Another program on this machine serves HTTPS | Stop that program, then start again |
| Sign-in shows "Invalid parameter: redirect_uri" | The address changed and the old data was kept, or Docker was started by hand on top of an older setup | `./start.sh fresh` |
| The browser shows a Keycloak error about the redirect or client | The app name or port in `.mcp.json` was changed | Copy the example file again |
| You sign in at Keycloak, then the client says it couldn't sign in. Keycloak's log says "Offline tokens not allowed" | Keycloak is still running an older setup without the stay-signed-in role | `./start.sh fresh` |
| You changed `realm.json` or a password line and nothing changed. Keycloak's log says "Realm already exists. Import skipped" | Keycloak reads its setup only into an empty database | Add `fresh` when you start. This also clears the pages |
| Keycloak says the user name or password is wrong | The password is the one in `.env` as it was at the last fresh start: `RESIDENTEXPERT_SAMPLE_PASSWORD` for the sample people, `RESIDENTEXPERT_FIRST_ADMIN_PASSWORD` for the first admin. Or the browser filled in an old saved one | Type it by hand. If you changed the line since, start again with `fresh` |
| Keycloak's own Account page says "Something went wrong" | A known fault in people loaded at start. ResidentExpert does not use that page | Go to the web app instead |
| Signed in, but every request is refused | The token was not accepted | Run `docker compose logs wiki` and look for `token refused` |
| "You don't have permission" | The user's group doesn't allow it | Add them to the right group in Keycloak, then sign in again |
| People or groups look out of date | Keycloak reads its setup only into an empty database | `./start.sh fresh` |

If it fails in a way this table doesn't cover, the two log commands to start with are
`docker compose logs wiki` and `docker compose logs keycloak`. The problems met so far, with
their causes, are listed in [STATUS.md](STATUS.md).
