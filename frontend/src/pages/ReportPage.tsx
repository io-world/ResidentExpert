import type { ReactNode } from "react";
import { api, type TokenRow } from "../api";
import { useLoad, useMe } from "../auth";
import { Link } from "../router";
import { Empty, Loading, Notice, PageTitle } from "../components/ui";

const n = (value: number) => value.toLocaleString("en-US");

function TokenTable({ label, rows }: { label: string; rows: TokenRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[30rem] border-y border-rule text-left">
        <thead>
          <tr className="border-b border-rule text-muted">
            <th scope="col" className="py-2 pr-4 font-normal">{label}</th>
            <th scope="col" className="py-2 pr-4 text-right font-normal">Calls to the AI</th>
            <th scope="col" className="py-2 pr-4 text-right font-normal">Tokens read</th>
            <th scope="col" className="py-2 pr-4 text-right font-normal">Tokens written</th>
            <th scope="col" className="py-2 text-right font-normal">Total</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {rows.map((row) => (
            <tr key={row.name}>
              <th scope="row" className="py-2 pr-4 font-bold">{row.name}</th>
              <td className="py-2 pr-4 text-right tabular-nums">{n(row.calls)}</td>
              <td className="py-2 pr-4 text-right tabular-nums">{n(row.input_tokens)}</td>
              <td className="py-2 pr-4 text-right tabular-nums">{n(row.output_tokens)}</td>
              <td className="py-2 text-right font-bold tabular-nums">{n(row.input_tokens + row.output_tokens)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <section className="mb-10">
      <h2 className="mb-1 text-xl font-bold">{title}</h2>
      {note && <p className="mb-3 max-w-[72ch] text-muted">{note}</p>}
      {children}
    </section>
  );
}

export function ReportPage() {
  const me = useMe();
  const { data, error } = useLoad(api.report);
  if (!data) return <Loading error={error} />;
  const { tokens, knowledge } = data;
  const anyTokens = tokens.periods[tokens.periods.length - 1].calls > 0;

  const facts: [string, number, string?][] = [
    ["Pages", knowledge.pages, "/pages"],
    ["Verified pages", knowledge.verified],
    ["Unverified pages", knowledge.unverified, me.can_approve ? "/review" : undefined],
    ["Proposals waiting to go live", knowledge.waiting, me.can_approve ? "/review" : undefined],
    ["Proposals live", knowledge.live],
    ["Proposals rejected", knowledge.rejected],
    ["Open health check findings", knowledge.open_findings, "/health-check"],
  ];

  return (
    <>
      <PageTitle>Report</PageTitle>
      <p className="mb-8 max-w-[72ch] text-muted">
        What {me.team}'s expert has spent on its own AI model, and where the team's knowledge stands.
      </p>

      <Section
        title="Tokens used by the server's AI"
        note="Tokens are how AI use is measured and billed. “Read” is what the AI was given: your sources and the existing pages. “Written” is what it produced. These are the provider's own counts for the server's model. What people spend in their own AI clients to ask and propose is on their own plans and is not counted here."
      >
        {!data.counts_tokens && (
          <Notice tone="warn">
            The stand-in model is in use. It calls no AI, so no tokens are spent. Set the model
            provider and a key in the server's settings file to use a real one.
          </Notice>
        )}
        {data.counts_tokens && <p className="mb-3">Model in use: <strong>{data.model}</strong></p>}
        <TokenTable label="Period" rows={tokens.periods} />
      </Section>

      <Section title="What the tokens went on" note="The last 30 days, by the job the AI was doing.">
        {tokens.by_purpose.length === 0
          ? <Empty>No AI calls in the last 30 days.</Empty>
          : <TokenTable label="Job" rows={tokens.by_purpose} />}
        <ul className="mt-3 max-w-[72ch] list-disc space-y-1 pl-6 text-muted">
          <li><strong>Finding related pages</strong> and <strong>Writing page changes</strong> happen on every proposal.</li>
          <li><strong>Rating a change</strong> happens when no fixed rule already decided it.</li>
          <li><strong>Health check</strong> is the AI part of the quick and full health checks.</li>
        </ul>
      </Section>

      <Section title="Day by day" note="The last 14 days. Days with no AI calls are left out.">
        {tokens.by_day.length === 0
          ? <Empty>No AI calls in the last 14 days.</Empty>
          : <TokenTable label="Day (UTC)" rows={[...tokens.by_day].reverse()} />}
      </Section>

      {anyTokens && tokens.by_model.length > 1 && (
        <Section title="By model" note="All time. More than one row means the model was changed.">
          <TokenTable label="Model" rows={tokens.by_model} />
        </Section>
      )}

      <Section title="Where the knowledge stands">
        <ul className="max-w-xl divide-y divide-rule border-y border-rule">
          {facts.map(([label, value, to]) => (
            <li key={label} className="flex items-baseline justify-between gap-4 py-2">
              {to ? <Link to={to} className="text-brand underline">{label}</Link> : <span>{label}</span>}
              <span className="font-bold tabular-nums">{n(value)}</span>
            </li>
          ))}
        </ul>
      </Section>
    </>
  );
}
