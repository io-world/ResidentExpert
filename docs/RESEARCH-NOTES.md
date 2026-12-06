# Research notes

Three research passes were run on 2026-12-05. This file records what each found and what was
done about it. Most of the studies cited are preprints measuring nearby tasks, not governed
business wikis, so treat the numbers as direction, not proof.

## 1. Critical review of the design

The question: what is good, what is bad, and what needs work in the alpha design.

### What held up

- **The core pattern fits.** Karpathy's LLM Wiki names a team wiki maintained by an AI, with
  people reviewing updates, as one of its uses.
- **Publish as unverified, verify later** matches established practice in support
  knowledge management and in at least one knowledge-base product.
- **Checking before publication works** when it is kept narrow instead of applied to everything.
- **The two-person rule, failing closed, and critical page types** are sound and cheap.
- **Running the write path on the server** matches published guidance on limiting what
  untrusted input can do.
- **All-or-nothing read access per wiki** is the honest choice, since compiled pages blend sources.

### What was wrong, and what was done

| Finding | Resolution |
|---|---|
| **Keycloak's MCP-specific features are still experimental** in 26.8, and it rejects one major client's registration document. | No experimental features. Each AI client is registered by hand, and an audience mapper ties tokens to the wiki. |
| **AI ratings change between runs.** Studies of AI judges found roughly one verdict in seven flips on a re-run, more on borderline items. | Hard rules in plain code run first. Rate-twice is an optional toggle. Lint is the backstop. Spot checks are optional. |
| **The same model wrote a change and rated it,** so one poisoned source could steer both. | The rater sees only the before-and-after of pages. An instruction scan was added. The approver sees the source beside the changes. Two-stage ingest is an optional setting. |
| **A git branch per proposal guarantees conflicts,** and an approval could apply to something other than what was reviewed. | Processing handles one change at a time; indexes and the log are built by code; an up-to-date check runs before publishing. |
| **The knowledge map identifies people** even without a per-person view, which matters legally in some countries. | Admin-only, optional, off by default. |
| **Reviewers of AI-written changes get less careful over time.** | The source is shown beside the changes. Spot checks are available. |
| **The index-only approach strains past a few hundred pages.** | Stated as the alpha's limit. Pages stay the source of truth so search can be added later. |
| **"Operating model" overclaimed** for something with no agent doing work. | ABOM is the framework and ResidentExpert is the proof. The agentic part is people's own AI clients and built agents working from the brain. |

### Other points taken up

- **Deliver core skills as tools,** since packaged prompts and skills aren't supported evenly.
- **Unverified content needs an owner.** Deep lint ranks the unverified pages by use and age.
- **Per-sentence tracing isn't reliable.** Status is tracked per page, by code.
- **Trusted contributors should be able to skip review,** as support teams already do. This
  became direct publish.
- **Rules that code can check** (pages touched, changed figures, removed text) were missing
  and were added.

### Points not taken up

- Starting on the Cautious review level by default. Balanced is the default, to keep
  knowledge flowing.
- An agent built into the alpha. Agents are something a BU builds.
- Making two-stage ingest mandatory. It is optional, because of cost.

## 2. Does a folder structure work better with Claude?

**Short answer: partly.** A folder structure of small markdown files helps, but mainly by
making navigation cheaper. It does not make answers more accurate on its own.

- **Where the claim comes from:** Anthropic's own guidance says folder hierarchies, file names,
  and timestamps are useful signals for an agent, and recommends loading information step by
  step. The Claude Code team has said searching files directly worked better than a vector
  database for code. Neither is a published benchmark.
- **What controlled tests found:** with the same content, flattening a hierarchy kept accuracy
  about the same but cost about half again as many navigation tokens. Misfiled content hurt
  accuracy. Very wide folders hurt.
- **What actually improves accuracy:** compiled summaries, indexes, and links, combined with
  moving through them in several steps.
- **Karpathy does not prescribe folders.** He describes an index organized by category and
  says the directory structure depends on the domain.
- **There is no evidence specific to Claude** compared with other models.

**What was adopted:** folders by page type, one level deep; a header block on every page;
indexes built by code; a page size limit of about 400 lines; pages as the source of truth with
search added later.

**What was deferred:** search. The research suggested adding simple keyword search now. At the
alpha's size the index already covers every page, so it was left as the first scaling step.

**One thing to remember for the AI tools:** a client connecting remotely doesn't have the
files. The benefits of folders have to be rebuilt as tools: an index tool, a list tool that
returns descriptions, a read tool that returns status and sources. That is the shape the
current tools follow.

## 3. Cloudflare Code Mode: does it matter for our server?

**Researched 5 December 2026. Nothing has been built from this yet.**

**The question:** Cloudflare's "Code Mode" changes how an AI uses tools like ours. Does it
matter for ResidentExpert?

**What Code Mode is.** Normally an AI calls one tool, reads the result, then decides the next
call. In Code Mode the tools are shown to the AI as a small programming library. The AI writes
a short script that calls several tools, loops, and filters, and only the script's final
result comes back to it. It saves the most when there are hundreds of tools, or when a lot of
data passes between tools that the AI doesn't need to read.

**Where it can live.** This is the part that matters for us.

| Where | Who chooses it | What it means for ResidentExpert |
|---|---|---|
| In the person's AI client | The client maker or the user | Our users may switch it on without telling us. The server sees ordinary tool calls. |
| In a gateway in front of many servers | A company's platform team | Not relevant. The main one is hosted by Cloudflare, and we are self-hosted. |
| In the server itself (tools replaced by "run this code") | The server's author | Not for us. It suits servers with thousands of functions, and it means running AI-written code inside the governance server. |

**The bottom line: don't adopt it, don't ignore it, design for it later.**

- **We have 16 tools.** The problem Code Mode solves is not our problem at this size.
- **Our governance holds.** Every call a script makes still arrives at the server as a separate
  call, checked against the caller's role and written to the audit trail. A script can't do
  anything the signed-in person couldn't do by hand. This is confirmed in OpenCode's
  documentation and is a strong inference for Claude Code, whose documentation doesn't spell
  it out.
- **What changes is speed and volume.** One approval in the person's AI client can now set off
  many actions in seconds. The two-person rule would still hold on paper, but an approver's
  script could publish or verify a whole list without a person reading each one.
- **Running Code Mode on our own server is ruled out.** Every self-hosted way to do it is
  marked experimental, which the project doesn't allow for security-critical parts. In August
  2026 researchers showed a break-out from Cloudflare's own sandbox that started from one
  planted instruction.

**Cheap steps worth taking during the alpha**

| Step | Why |
|---|---|
| Limit how often one person can call review, publish, reject, verify, and update a setting, and record it when a limit is hit | Stops a script from doing an approver's judging for them in bulk |
| Give every read tool a fixed, declared result shape | Scripts, and every other client, can read results reliably. The official Python library publishes the shape from the function's return type. |
| Mark each tool as read-only or as one that changes things | A hint that helps clients decide when to ask the person first. It is not a security control. |
| Return long lists a page at a time, with a maximum page size | Keeps any one result small and lets a script loop cleanly |
| Record a request ID, the client app, and any session details the client sends | A burst of calls from one script can be grouped in the audit trail |
| Tell approvers who use a code-writing client to set it to ask before our governance tools | Advisory only. The server never relies on it. |
| Run one test with Claude Code's Code Mode and with OpenCode against a test copy | Confirms in our own logs that each scripted call arrives separately and is role-checked |

**Later, when the wiki grows or a person is connected to several BU wikis**

- A search tool that returns ranked snippets with stable page IDs. This gives most of what
  Code Mode would, to every client, under our own access rules.
- A capped tool for reading several pages in one call.
- Identical tool names and result shapes in every BU's ResidentExpert, so one script can ask
  several of them the same question. Asking across several wikis is the one place Code Mode in
  the client is likely to help.
- Possibly a confirmation step on the server for publish and verify, if approvers start
  automating approvals.

**Revisit running it on the server only if** the tool count grows into the dozens and many
users have clients without their own Code Mode or tool search, or a self-hosted sandbox appears
that is not experimental and has been independently audited.

**How sure this is**

- High: that it barely matters at 16 tools, and that we should not run it on the server.
- Medium to high: that Claude Code sends each scripted call separately. The test above settles it.
- Medium: the benefit across several wikis. That is reasoning, not a measurement.
- Most of the performance figures come from Cloudflare and Anthropic, who sell these features.
  One independent study agrees on the direction (fewer tokens, faster) and stresses the
  security cost.
- This area moves fast. Claude Code's Code Mode shipped in November 2026 as experimental and off
  by default. Check the current status before any decision that depends on it.

**Sources**

- Cloudflare, "Code Mode: the better way to use MCP": https://blog.cloudflare.com/code-mode/
- Cloudflare, Code Mode for its whole API: https://blog.cloudflare.com/code-mode-mcp/
- Anthropic, "Code execution with MCP": https://www.anthropic.com/engineering/code-execution-with-mcp
- Anthropic, advanced tool use: https://www.anthropic.com/engineering/advanced-tool-use
- Claude Code's Code Mode documentation: https://code.claude.com/docs/en/code-mode
- OpenCode on MCP servers and Code Mode: https://opencode.ai/docs/mcp-servers/
- "Where Code Mode belongs in the MCP stack" (Agentic AI Foundation): https://aaif.io/blog/where-code-mode-belongs-in-the-mcp-stack
- Check Point Research on the sandbox break-out: https://research.checkpoint.com/2026/when-agentic-glue-melts/
- Independent study of tool calls versus code execution: https://arxiv.org/abs/2602.15945
- Declared result shapes in the MCP Python library: https://py.sdk.modelcontextprotocol.io/servers/structured-output/

## Sources worth keeping

- Karpathy's LLM Wiki write-up: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- Keycloak's guide to MCP authorization: https://www.keycloak.org/securing-apps/mcp-authz-server
- Design patterns for securing AI agents against prompt injection: https://arxiv.org/pdf/2506.08837
- Consistency of AI judges between runs: https://arxiv.org/pdf/2606.13685v1
- Reviewer habituation with AI-written changes: https://arxiv.org/pdf/2606.22721
- Wiki navigation compared with search-based retrieval: https://arxiv.org/abs/2605.18490
- Hierarchical, flattened, and shuffled file layouts compared: https://arxiv.org/pdf/2610.22273
- Anthropic on context engineering for agents: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Support knowledge practice (KCS v6): https://library.serviceinnovation.org/KCS/KCS_v6/KCS_v6_Practices_Guide/030/040/010/030
- Claude Code's MCP documentation: https://code.claude.com/docs/en/mcp
