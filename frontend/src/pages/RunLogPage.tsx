import { api } from "../api";
import { useLoad } from "../auth";
import { Empty, Loading, PageTitle, Tag, when } from "../components/ui";

const seconds = (ms: number) => (ms < 1000 ? "under a second" : `${(ms / 1000).toFixed(1)} seconds`);

export function RunLogPage() {
  const { data, error } = useLoad(api.runs);
  if (!data) return <Loading error={error} />;
  const ingest = data.runs.filter((run) => run.skill === "ingest");
  const lint = data.runs.filter((run) => run.skill === "lint");

  return (
    <>
      <PageTitle>Run log</PageTitle>
      <p className="mb-8 max-w-[72ch] text-muted">
        Every time the server runs a skill by itself, it is written here: when it ran, what set it
        off, and what came out. What people did is in the audit trail.
      </p>

      <h2 className="mb-2 text-xl font-bold">Ingest</h2>
      <p className="mb-3 max-w-[72ch] text-muted">
        Runs each time someone proposes, and again before publishing if pages changed after the
        change was drafted.
      </p>
      {ingest.length === 0 && <Empty>Ingest has not run yet.</Empty>}
      <ul className="mb-10 divide-y divide-rule">
        {ingest.map((run) => (
          <li key={run.id} className="grid gap-x-6 py-3 sm:grid-cols-[11rem_1fr]">
            <span className="text-muted">{when(run.at)} UTC</span>
            <span>
              <span className="font-bold">{run.subject}</span>{" "}
              {run.ok ? <Tag tone="verified">Completed</Tag> : <Tag tone="refused">Failed</Tag>}
              <span className="block">{run.outcome}</span>
              <span className="block text-muted">
                Set off by: {run.reason.charAt(0).toLowerCase() + run.reason.slice(1)} ({run.started_by}). Model: {run.model}. Took{" "}
                {seconds(run.duration_ms)}.
              </span>
            </span>
          </li>
        ))}
      </ul>

      <h2 className="mb-2 text-xl font-bold">Health check</h2>
      <p className="mb-3 max-w-[72ch] text-muted">
        The quick health check runs after each publish. The full health check runs on the schedule
        in Settings, or when someone runs it from the Health check page.
      </p>
      {!data.lint_built ? (
        <Empty>
          The health check is not built yet, so it has never run. When it is, every quick and full run
          will be listed here with what it found.
        </Empty>
      ) : (
        <>
          {lint.length === 0 && <Empty>The health check has not run yet.</Empty>}
          <ul className="divide-y divide-rule">
            {lint.map((run) => (
              <li key={run.id} className="grid gap-x-6 py-3 sm:grid-cols-[11rem_1fr]">
                <span className="text-muted">{when(run.at)} UTC</span>
                <span>
                  <span className="font-bold">{run.mode === "deep" ? "Full" : "Quick"} health check</span>{" "}
                  {run.ok ? <Tag tone="verified">Completed</Tag> : <Tag tone="refused">Failed</Tag>}
                  <span className="block">{run.outcome}</span>
                  <span className="block text-muted">
                    Set off by: {run.reason.charAt(0).toLowerCase() + run.reason.slice(1)} ({run.started_by}).
                    Checked with: {run.model}. Took {seconds(run.duration_ms)}.
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
