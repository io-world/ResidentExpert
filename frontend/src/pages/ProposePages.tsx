import { useState, type FormEvent } from "react";
import { api, type ProposeResult } from "../api";
import { useLoad } from "../auth";
import { Link } from "../router";
import { Button, Empty, Loading, Notice, PageTitle, Tag } from "../components/ui";

export function ProposePage() {
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ProposeResult | null>(null);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    api.propose(title, source).then(
      (outcome) => {
        setResult(outcome);
        setBusy(false);
      },
      (problem: Error) => {
        setError(problem.message);
        setBusy(false);
      },
    );
  };

  if (result) return <Result result={result} again={() => { setResult(null); setTitle(""); setSource(""); }} />;

  return (
    <>
      <PageTitle>Propose</PageTitle>
      <p className="mb-6 max-w-[70ch] text-muted">
        Paste a source or write a correction. The wiki drafts the page changes, checks them, and tells
        you whether they went live or are waiting for a second person.
      </p>
      {error && <Notice tone="bad">{error}</Notice>}
      <form onSubmit={submit} className="max-w-3xl">
        <label htmlFor="title" className="mb-1 block font-bold">Title</label>
        <input
          id="title" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)}
          className="mb-5 w-full rounded-md border border-rule bg-surface px-3 py-2"
        />
        <label htmlFor="source" className="mb-1 block font-bold">Source text</label>
        <textarea
          id="source" required value={source} onChange={(e) => setSource(e.target.value)} rows={12}
          className="mb-5 w-full rounded-md border border-rule bg-surface px-3 py-2 font-serif text-[1.0625rem]"
        />
        <Button disabled={busy}>{busy ? "Drafting changes…" : "Propose"}</Button>
      </form>
    </>
  );
}

function Result({ result, again }: { result: ProposeResult; again: () => void }) {
  if (result.status === "nothing_to_change")
    return (
      <>
        <PageTitle>Nothing to change</PageTitle>
        <Notice tone="warn">{result.message}</Notice>
        <Button tone="plain" onClick={again}>Propose something else</Button>
      </>
    );

  const held = result.status === "waiting_for_approval";
  return (
    <>
      <PageTitle>{held ? "Waiting for approval" : "Live in the wiki"}</PageTitle>
      <Notice tone={held ? "wait" : "good"}>
        <p className="font-bold">
          {held ? "A second person needs to approve this." : "Published, and marked unverified."}
        </p>
        <p>{result.why}</p>
      </Notice>
      <h2 className="mb-1 font-bold">Pages</h2>
      <ul className="mb-5">
        {result.pages?.map((page) => (
          <li key={page.path}>
            <span className="capitalize">{page.action}</span>:{" "}
            {held ? page.path : (
              <Link to={`/wiki/page?path=${encodeURIComponent(page.path)}`} className="text-brand underline">
                {page.path}
              </Link>
            )}
          </li>
        ))}
      </ul>
      {result.rating && (
        <p className="mb-5">Rated <strong>{result.rating}</strong>. {result.rating_reason}</p>
      )}
      {!!result.rules_fired?.length && (
        <>
          <h2 className="mb-1 font-bold">Rules that fired</h2>
          <ul className="mb-5 list-disc pl-5">
            {result.rules_fired.map((rule) => <li key={rule}>{rule}</li>)}
          </ul>
        </>
      )}
      <p className="flex flex-wrap gap-3">
        <Button onClick={again}>Propose another</Button>
        <Link to="/mine" className="self-center text-brand underline">See my proposals</Link>
      </p>
    </>
  );
}

const STATE = {
  held: { label: "Waiting for approval", tone: "held" },
  published: { label: "Published", tone: "verified" },
  rejected: { label: "Rejected", tone: "refused" },
  withdrawn: { label: "Withdrawn", tone: "neutral" },
} as const;

export function MyProposalsPage() {
  const { data, error, reload } = useLoad(api.myProposals);
  const [problem, setProblem] = useState<string | null>(null);
  if (!data) return <Loading error={error} />;
  const proposals = [...data.proposals].reverse();

  const withdraw = (id: number) =>
    api.withdraw(id).then(reload, (failure: Error) => setProblem(failure.message));

  return (
    <>
      <PageTitle>My proposals</PageTitle>
      {problem && <Notice tone="bad">{problem}</Notice>}
      {proposals.length === 0 && <Empty>You have not proposed anything yet.</Empty>}
      <ul className="divide-y divide-rule">
        {proposals.map((proposal) => (
          <li key={proposal.proposal_id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
            <div>
              <span className="font-bold">{proposal.title}</span>{" "}
              <Tag tone={STATE[proposal.status].tone}>{STATE[proposal.status].label}</Tag>
              {proposal.decision_reason && <p className="text-muted">Reason: {proposal.decision_reason}</p>}
            </div>
            {proposal.status === "held" && (
              <Button tone="plain" onClick={() => withdraw(proposal.proposal_id)}>Withdraw</Button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
