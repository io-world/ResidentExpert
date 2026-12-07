import { useState, type FormEvent } from "react";
import { api, type ChangeLine } from "../api";
import { useLoad } from "../auth";
import { Link, useRouter } from "../router";
import { Button, Empty, Loading, Notice, PageTitle, Tag, when } from "../components/ui";

/**
 * One place for an approver's one job: read what a colleague wrote and say whether it is right.
 * The review level decides when that happens. A waiting change is read before it goes live;
 * an unverified page is read after. The two sections are the same job at two moments.
 */
export function ReviewListPage() {
  return (
    <>
      <PageTitle>Review</PageTitle>
      <p className="mb-8 max-w-[70ch] text-muted">
        Every change gets a second person once. Changes that matter more wait here until you
        publish or reject them. The rest went live straight away, unverified, and wait for you to
        verify them. The review level decides which is which.
      </p>
      <WaitingSection />
      <UnverifiedSection />
    </>
  );
}

function WaitingSection() {
  const { data, error } = useLoad(api.approvals);
  if (!data) return <Loading error={error} />;

  return (
    <section className="mb-10">
      <h2 className="mb-1 text-xl font-bold">Waiting to go live ({data.proposals.length})</h2>
      <p className="mb-3 max-w-[70ch] text-muted">
        Nobody can read these yet. Publish one and it goes live verified; reject it and it never goes live.
      </p>
      {data.proposals.length === 0 && <Empty>Nothing is waiting.</Empty>}
      <ul className="divide-y divide-rule">
        {data.proposals.map((proposal) => (
          <li key={proposal.proposal_id} className="py-4">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <Link to={`/approvals/${proposal.proposal_id}`} className="text-lg font-bold text-brand-deep underline">
                {proposal.title}
              </Link>
              {proposal.changed_since_review && <Tag tone="refused">changed since review</Tag>}
              {proposal.going_stale && !proposal.changed_since_review && <Tag tone="unverified">going stale</Tag>}
              {!proposal.you_can_publish && <Tag>your own</Tag>}
            </div>
            <p className="text-muted">
              Proposed by {proposal.proposed_by} on {when(proposal.created_at)} UTC,{" "}
              {proposal.pages === 1 ? "1 page" : `${proposal.pages} pages`}.
            </p>
            <p>
              Waiting because: {proposal.rules_fired.join("; ") || `rated ${proposal.rating}`}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** One page's before-and-after. Added lines carry a solid rule, removed lines are struck through. */
function Changes({ lines }: { lines: ChangeLine[] }) {
  return (
    <div className="font-serif text-[1.0625rem] leading-relaxed">
      {lines.map((line, index) => {
        if (line.kind === "added")
          return (
            <div key={index} className="border-l-3 border-verified bg-verified-tint py-0.5 pl-3">
              <span className="sr-only">Added: </span>
              {line.text || " "}
            </div>
          );
        if (line.kind === "removed")
          return (
            <div key={index} className="border-l-3 border-refused bg-refused-tint py-0.5 pl-3 text-refused line-through">
              <span className="sr-only">Removed: </span>
              {line.text || " "}
            </div>
          );
        return (
          <div key={index} className="border-l-3 border-transparent py-0.5 pl-3 text-muted">
            {line.text || " "}
          </div>
        );
      })}
    </div>
  );
}

export function ReviewPage({ id }: { id: number }) {
  const { navigate } = useRouter();
  const { data: view, error, reload } = useLoad(() => api.approval(id), [id]);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  if (!view) return <Loading error={error} />;

  const fail = (failure: Error) => {
    setProblem(failure.message);
    setBusy(false);
  };
  const publish = () => {
    setBusy(true);
    setProblem(null);
    api.publish(id).then((outcome) => {
      if (outcome.status === "live_verified") navigate("/review");
      else {
        setBusy(false);
        reload(); // the redrafted change comes back marked "changed since review"
      }
    }, fail);
  };
  const reject = (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    api.reject(id, reason).then(() => navigate("/review"), fail);
  };

  const reasons = [...view.rules_fired];
  if (view.rating) reasons.push(`Rated ${view.rating}. ${view.rating_reason ?? ""}`);

  return (
    <>
      <p className="mb-3">
        <Link to="/review" className="text-brand underline">Review</Link>
      </p>
      <PageTitle>{view.title}</PageTitle>
      {problem && <Notice tone="bad">{problem}</Notice>}
      {view.changed_since_review && (
        <Notice tone="bad">
          Pages changed after this was drafted, and the redrafted change is different. Review it
          again before publishing.
        </Notice>
      )}
      <p className="mb-1 text-muted">Proposed by {view.proposed_by}.</p>
      <h2 className="mb-1 mt-5 font-bold">Why it is waiting</h2>
      <ul className="mb-8 list-disc pl-5">
        {(reasons.length ? reasons : ["The review level makes this change wait for a second person."]).map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>

      <div className="grid gap-8 lg:grid-cols-2">
        <section>
          <h2 className="mb-2 font-bold">Source</h2>
          <div className="knowledge whitespace-pre-wrap border border-rule bg-surface px-5 py-4">
            {view.source}
          </div>
        </section>
        <section>
          <h2 className="mb-2 font-bold">Changes to the pages</h2>
          {view.changes.map((change) => (
            <div key={change.path} className="mb-5 border border-rule bg-surface px-5 py-4">
              <p className="mb-1 flex flex-wrap items-baseline gap-x-2">
                <span className="font-bold">{change.title}</span>
                <Tag>{change.action === "create" ? "new page" : "updated page"}</Tag>
                <Tag>{change.type}</Tag>
              </p>
              <p className="mb-3 text-sm text-muted">{change.path}</p>
              <Changes lines={change.lines} />
            </div>
          ))}
        </section>
      </div>

      {view.is_your_own ? (
        <Notice tone="warn">
          This is your own proposal. The two-person rule means someone else has to publish it.
        </Notice>
      ) : (
        <div className="mt-8 border-t border-rule pt-6">
          <Button onClick={publish} disabled={busy}>Publish</Button>
          <p className="mt-2 text-muted">It goes live verified, with your name on it.</p>
          <form onSubmit={reject} className="mt-6 max-w-xl">
            <label htmlFor="reason" className="mb-1 block font-bold">Or reject, with a reason</label>
            <input
              id="reason" required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)}
              className="mb-3 w-full rounded-md border border-rule bg-surface px-3 py-2"
            />
            <Button tone="danger" disabled={busy}>Reject</Button>
          </form>
        </div>
      )}
    </>
  );
}

function UnverifiedSection() {
  const { data, error, reload } = useLoad(api.unverified);
  const [problem, setProblem] = useState<string | null>(null);
  if (!data) return <Loading error={error} />;

  const verify = (path: string) =>
    api.verify(path).then(reload, (failure: Error) => setProblem(failure.message));

  return (
    <section>
      <h2 className="mb-1 text-xl font-bold">Live, unverified ({data.pages.length})</h2>
      <p className="mb-3 max-w-[70ch] text-muted">
        Anyone can already read these, marked unverified. Read a page before you verify it.
      </p>
      {problem && <Notice tone="bad">{problem}</Notice>}
      {data.pages.length === 0 && <Empty>Every live page is verified.</Empty>}
      <ul className="space-y-2">
        {data.pages.map((page) => (
          <li key={page.path} className="margin-unverified flex flex-wrap items-center justify-between gap-x-6 gap-y-2 bg-surface py-3 pl-4 pr-3">
            <div>
              <Link to={`/pages/read?path=${encodeURIComponent(page.path)}`} className="font-serif text-lg font-semibold text-brand-deep underline">
                {page.title}
              </Link>
              <p className="text-muted">{page.type} page, updated {page.updated}</p>
            </div>
            {page.you_can_verify ? (
              <Button onClick={() => verify(page.path)}>Verify</Button>
            ) : (
              <span className="text-muted">Your own change. Someone else verifies it.</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
