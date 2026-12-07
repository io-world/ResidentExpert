// One description of the six core skills, shown on both About and Setup so they can't drift apart.
import type { ReactNode } from "react";
import { Tag } from "./ui";

export const LINT_MODES: { name: string; when: string; scope: string; checks: string; purpose: string }[] = [
  {
    name: "Quick health check",
    when: "Right after each publish.",
    scope: "The changed pages and the pages that link to them.",
    checks: "Contradictions with neighboring pages, new duplicates, broken links and citations, missing header fields, pages that don't fit their type, and instruction-like text.",
    purpose: "Shortens the time a bad unverified change stays live.",
  },
  {
    name: "Full health check",
    when: "On the schedule an admin sets (weekly to start), or when an approver or admin runs it.",
    scope: "Every page.",
    checks: "Contradictions between pages that don't link to each other, stale content, orphan pages, missing pages, and gaps from questions nobody could answer. It also ranks the unverified pages so approvers know what to check first.",
    purpose: "Catches slow problems that no single change causes.",
  },
];

export function LintModes() {
  return (
    <ul className="mt-3 space-y-3">
      {LINT_MODES.map((mode) => (
        <li key={mode.name} className="border-l-3 border-rule pl-4">
          <p className="font-bold">{mode.name}</p>
          <p><span className="text-muted">When:</span> {mode.when}</p>
          <p><span className="text-muted">Looks at:</span> {mode.scope}</p>
          <p><span className="text-muted">Checks:</span> {mode.checks}</p>
          <p><span className="text-muted">Why:</span> {mode.purpose}</p>
        </li>
      ))}
    </ul>
  );
}

/** The health check, and the ingest step that sits behind Propose. */
export function ServerSkills({ runLog }: { runLog?: ReactNode }) {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      <li className="py-4">
        <p className="mb-1">
          <span className="mr-2 text-lg font-bold">Health check</span>
          <Tag>Runs by itself</Tag>
        </p>
        <p>
          Looks for problems across the pages and sends what it finds to approvers. It has two sizes.
          Engineers know this as lint.
        </p>
        <LintModes />
        <p className="mt-3">
          A link whose page has moved is repaired automatically, because that doesn't change what
          the pages say. Everything else is flagged for an approver. A page that passes the health
          check is still unverified until a person verifies it.
        </p>
        <p className="mt-3 text-muted">
          Built so far: the checks done by code. The checks that need the AI's judgment
          (contradictions, pages that cover the same thing, out-of-date content) are wired in but
          have not been tested on real material. The health check proposing its own content fixes
          is not built.
        </p>
      </li>
      <li className="py-4">
        <p className="mb-1">
          <span className="mr-2 text-lg font-bold">Behind Propose: ingest</span>
          <Tag>Not a skill you use</Tag>
        </p>
        <p>
          When you propose, the server's AI turns your source into page changes, with a link back to
          where each fact came from. That step is called ingest. It runs every time someone proposes,
          and again before publishing if pages changed in the meantime. Nobody calls it directly.
        </p>
      </li>
      {runLog && <li className="py-4">{runLog}</li>}
    </ul>
  );
}

/** The six skills, in the order a change moves through them. Shown on About and Setup. */
export const SKILLS: { name: string; who: string; what: string }[] = [
  { name: "Propose", who: "Contributors and up", what: "Hand over a source or a correction." },
  { name: "Ask", who: "Everyone", what: "Ask a question and get an answer with the pages it came from, each marked verified or unverified." },
  { name: "Health check", who: "Runs by itself", what: "Looks for problems across the pages. A quick one each time a change goes live, a full one on a schedule." },
  { name: "Review", who: "Approvers", what: "See a waiting change beside its source, with why it is waiting." },
  { name: "Publish", who: "Approvers", what: "Let a waiting change go live, or verify a page that went live unverified." },
  { name: "Reject", who: "Approvers", what: "Turn a waiting change down, with a reason." },
];

/** How Karpathy's original LLM Wiki maps onto ResidentExpert. */
const KARPATHY: { his: string; ours: string; note: string }[] = [
  {
    his: "Ingest",
    ours: "Propose",
    note: "In his pattern you tell the AI to ingest a source and it updates the pages right away. Here you propose, the server does the ingesting behind it, and the change is checked before it counts.",
  },
  {
    his: "Query",
    ours: "Ask",
    note: "The same idea. Here every page behind an answer is labeled verified or unverified.",
  },
  {
    his: "Lint",
    ours: "Health check",
    note: "The same idea, in two sizes: a quick one after each publish and a full one on a schedule.",
  },
  {
    his: "No equivalent",
    ours: "Review, Publish, Reject",
    note: "New here. His pattern is for one person, so there is nobody to check the AI's work. A team needs a second person on the changes that matter.",
  },
  {
    his: "Raw sources",
    ours: "Sources",
    note: "The same. Original documents are kept and never edited.",
  },
  {
    his: "The wiki",
    ours: "Pages",
    note: "The same: pages the AI writes and keeps up to date. Here each one also carries a verified or unverified label.",
  },
  {
    his: "Index and log",
    ours: "Index and log",
    note: "In his pattern the AI maintains them. Here code builds them, so they can't be wrong or out of date.",
  },
  {
    his: "The schema",
    ours: "Page types and settings",
    note: "His schema is a note telling the AI how the wiki is organized. Here an admin sets the page types and the rules, and the server enforces them.",
  },
];

export function KarpathyMap() {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      {KARPATHY.map((row) => (
        <li key={row.his + row.ours} className="py-3">
          <p className="font-bold">
            <span className="font-normal text-muted">Karpathy: </span>
            {row.his}
            <span className="mx-2 font-normal text-muted" aria-hidden="true">→</span>
            <span className="sr-only"> becomes </span>
            <span className="font-normal text-muted">ResidentExpert: </span>
            {row.ours}
          </p>
          <p>{row.note}</p>
        </li>
      ))}
    </ul>
  );
}
