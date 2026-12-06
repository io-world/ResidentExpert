// One description of the six core skills, shown on both About and Setup so they can't drift apart.
import type { ReactNode } from "react";
import { Tag } from "./ui";

export const LINT_MODES: { name: string; when: string; scope: string; checks: string; purpose: string }[] = [
  {
    name: "Quick lint",
    when: "Right after each publish.",
    scope: "The changed pages and the pages that link to them.",
    checks: "Contradictions with neighboring pages, new duplicates, broken links and citations, missing header fields, pages that don't fit their type, and instruction-like text.",
    purpose: "Shortens the time a bad unverified change stays live.",
  },
  {
    name: "Deep lint",
    when: "On the schedule an admin sets (weekly to start), or when an approver or admin runs it.",
    scope: "The whole wiki.",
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

/** The two skills nobody calls directly. */
export function ServerSkills({ runLog }: { runLog?: ReactNode }) {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      <li className="py-4">
        <p className="mb-1">
          <span className="mr-2 text-lg font-bold">Ingest</span>
          <Tag>Runs on the server</Tag>
        </p>
        <p>
          Turns a source into page changes, with a link back to where each fact came from. It runs
          every time someone proposes, and again before publishing if the wiki changed in the
          meantime. Nobody calls it directly.
        </p>
      </li>
      <li className="py-4">
        <p className="mb-1">
          <span className="mr-2 text-lg font-bold">Lint</span>
          <Tag>Runs on the server</Tag>
        </p>
        <p>
          Checks the health of the wiki and sends what it finds to approvers. It has two modes.
        </p>
        <LintModes />
        <p className="mt-3">
          A link whose page has moved is repaired automatically, because that doesn't change what
          the wiki says. Everything else is flagged for an approver. A page that passes lint is
          still unverified until a person verifies it.
        </p>
        <p className="mt-3 text-muted">
          Built so far: the checks done by code. The checks that need the AI's judgment
          (contradictions, pages that cover the same thing, out-of-date content) are wired in but
          have not been tested on real material. Lint proposing its own content fixes is not built.
        </p>
      </li>
      {runLog && <li className="py-4">{runLog}</li>}
    </ul>
  );
}
