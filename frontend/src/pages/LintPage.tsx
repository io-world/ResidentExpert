import { useState } from "react";
import { api, type LintFinding, type LintReport, type SkillRun } from "../api";
import { useLoad } from "../auth";
import { Link } from "../router";
import { Button, Empty, Loading, Notice, PageTitle, Tag, when } from "../components/ui";

const SCHEDULE: Record<string, string> = {
  off: "The full health check has no schedule. It runs only when someone runs it here.",
  daily: "The full health check runs by itself once a day.",
  weekly: "The full health check runs by itself once a week.",
  monthly: "The full health check runs by itself once a month.",
};

function LastRun({ label, run }: { label: string; run: SkillRun | null }) {
  return (
    <li className="py-3">
      <span className="font-bold">{label}</span>{" "}
      {!run && <span className="text-muted">has not run yet.</span>}
      {run && (
        <>
          <span>last ran {when(run.at)} UTC</span>{" "}
          {run.ok ? <Tag tone="verified">Completed</Tag> : <Tag tone="refused">Failed</Tag>}
          <span className="block text-muted">{run.outcome}</span>
        </>
      )}
    </li>
  );
}

function PagePath({ finding }: { finding: LintFinding }) {
  return finding.page_exists ? (
    <Link to={`/pages/read?path=${encodeURIComponent(finding.path)}`} className="text-brand underline">
      {finding.path}
    </Link>
  ) : (
    <span>{finding.path}</span>
  );
}

export function LintPage() {
  const { data, error } = useLoad(api.lint);
  const [fresh, setFresh] = useState<LintReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [dismissing, setDismissing] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const report = fresh ?? data;
  if (!report) return <Loading error={error} />;

  const act = (action: Promise<LintReport>) => {
    setProblem(null);
    setBusy(true);
    action.then(
      (next) => { setFresh(next); setBusy(false); },
      (failure: Error) => { setProblem(failure.message); setBusy(false); },
    );
  };
  const dismiss = (finding: LintFinding) => {
    if (!reason.trim()) return;
    act(api.dismissFinding(finding.id, reason.trim()));
    setDismissing(null);
    setReason("");
  };

  const groups = new Map<string, LintFinding[]>();
  for (const finding of report.findings) {
    groups.set(finding.kind_label, [...(groups.get(finding.kind_label) ?? []), finding]);
  }

  return (
    <>
      <PageTitle aside={<Button disabled={busy} onClick={() => act(api.runLint())}>
        {busy ? "Running…" : "Run a full health check now"}
      </Button>}>
        Health check
      </PageTitle>
      <p className="mb-6 max-w-[72ch] text-muted">
        The health check looks for problems across the pages. Review what it flags here in place of re-reading every
        page. A page with no findings is still unverified until a person verifies it.
      </p>
      {problem && <Notice tone="bad">{problem}</Notice>}

      <ul className="mb-3 divide-y divide-rule border-y border-rule">
        <LastRun label="Quick health check" run={report.last_quick} />
        <LastRun label="Full health check" run={report.last_deep} />
      </ul>
      <p className="mb-2 max-w-[72ch] text-muted">
        {report.quick_lint
          ? "The quick health check runs after every publish."
          : "The quick health check is switched off in Settings."}{" "}
        {SCHEDULE[report.deep_lint_schedule]}
      </p>
      <p className="mb-10 max-w-[72ch] text-muted">
        {report.ai_checks
          ? "The AI checks (contradictions, pages that cover the same thing, pages that don't fit their type) are on. They have not been tested on real material yet, so treat what they flag as a suggestion."
          : "Only the code checks are running. The AI checks (contradictions, pages that cover the same thing) need a real model, which is not switched on."}
      </p>

      <h2 className="mb-3 text-xl font-bold">
        Findings <span className="font-normal text-muted">({report.findings.length} open)</span>
      </h2>
      {report.findings.length === 0 && <Empty>Nothing is flagged.</Empty>}
      {[...groups.entries()].map(([label, findings]) => (
        <section key={label} className="mb-6">
          <h3 className="mb-1 font-bold">
            {label} <span className="font-normal text-muted">({findings.length})</span>
          </h3>
          <ul className="divide-y divide-rule border-y border-rule">
            {findings.map((finding) => (
              <li key={finding.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
                <div className="max-w-[64ch]">
                  <PagePath finding={finding} />{" "}
                  {finding.source === "ai" && <Tag tone="unverified">Found by AI</Tag>}
                  <p>{finding.message}</p>
                  <p className="text-muted">First seen {when(finding.first_seen)} UTC.</p>
                </div>
                {report.can_dismiss && dismissing !== finding.id && (
                  <Button tone="plain" disabled={busy} onClick={() => { setDismissing(finding.id); setReason(""); }}>
                    Not a problem
                  </Button>
                )}
                {dismissing === finding.id && (
                  <form
                    className="flex w-full flex-wrap items-end gap-3"
                    onSubmit={(event) => { event.preventDefault(); dismiss(finding); }}
                  >
                    <label className="grow">
                      <span className="mb-1 block font-bold">Why is this not a problem?</span>
                      <input
                        autoFocus required value={reason} onChange={(e) => setReason(e.target.value)}
                        className="w-full rounded-md border border-rule bg-surface px-3 py-2"
                      />
                    </label>
                    <Button disabled={busy || !reason.trim()}>Dismiss</Button>
                    <Button type="button" tone="plain" onClick={() => setDismissing(null)}>Cancel</Button>
                  </form>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}

      <h2 className="mb-1 mt-10 text-xl font-bold">Check these first</h2>
      <p className="mb-3 max-w-[72ch] text-muted">
        The unverified pages, in the order most worth a person's time: critical page types, then
        pages that others link to, then the oldest.
      </p>
      {report.check_first.length === 0 && <Empty>Every page is verified.</Empty>}
      <ol className="divide-y divide-rule border-y border-rule">
        {report.check_first.map((page, index) => (
          <li key={page.path} className="grid gap-x-4 py-3 sm:grid-cols-[2rem_1fr]">
            <span className="text-muted">{index + 1}.</span>
            <span>
              <Link to={`/pages/read?path=${encodeURIComponent(page.path)}`} className="font-bold text-brand-deep underline">
                {page.title}
              </Link>
              <span className="block text-muted">
                {page.why}. Updated {page.updated}.
              </span>
            </span>
          </li>
        ))}
      </ol>
    </>
  );
}
