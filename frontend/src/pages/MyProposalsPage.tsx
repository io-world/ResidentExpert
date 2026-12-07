import { useState } from "react";
import { api, type MyProposal } from "../api";
import { useLoad } from "../auth";
import { Button, Empty, Loading, Notice, PageTitle, Tag } from "../components/ui";

/** One word per idea: waiting or live, and for a live one, verified or unverified. */
function state(proposal: MyProposal) {
  if (proposal.status === "waiting") return { label: "Waiting to go live", tone: "held" } as const;
  if (proposal.status === "live")
    return proposal.page_status === "verified"
      ? ({ label: "Live, verified", tone: "verified" } as const)
      : ({ label: "Live, unverified", tone: "unverified" } as const);
  if (proposal.status === "rejected") return { label: "Rejected", tone: "refused" } as const;
  return { label: "Withdrawn", tone: "neutral" } as const;
}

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
      {proposals.length === 0 && (
        <Empty>You have not proposed anything yet. Proposals are made from your AI client.</Empty>
      )}
      <ul className="divide-y divide-rule">
        {proposals.map((proposal) => (
          <li key={proposal.proposal_id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
            <div>
              <span className="font-bold">{proposal.title}</span>{" "}
              <Tag tone={state(proposal).tone}>{state(proposal).label}</Tag>
              {proposal.decision_reason && <p className="text-muted">Reason: {proposal.decision_reason}</p>}
            </div>
            {proposal.status === "waiting" && (
              <Button tone="plain" onClick={() => withdraw(proposal.proposal_id)}>Withdraw</Button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
