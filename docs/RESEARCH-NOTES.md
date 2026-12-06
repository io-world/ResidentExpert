# Research notes

Two research passes were run on 2026-12-05. This file records what each found and what was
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
