import { api } from "../api";
import { useLoad, useMe } from "../auth";
import { Link } from "../router";
import { Loading, PageTitle } from "../components/ui";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function HomePage() {
  const me = useMe();
  const { data, error } = useLoad(api.home);
  if (!data) return <Loading error={error} />;

  const lines: { text: string; to: string; action: string }[] = [];
  if (data.waiting !== undefined && data.unverified_pages !== undefined)
    lines.push({
      text: `To review: ${plural(data.waiting, "change is", "changes are")} waiting to go live, and ${plural(data.unverified_pages, "live page is", "live pages are")} unverified.`,
      to: "/review",
      action: "Open Review",
    });
  lines.push({
    text: `${me.team}'s expert holds ${plural(data.total_pages, "page", "pages")}.`,
    to: "/pages",
    action: "Browse the pages",
  });
  if (me.can_propose)
    lines.push({
      text: "Proposals are made from your AI client. Track yours here.",
      to: "/mine",
      action: "See my proposals",
    });
  lines.push({
    text: "New here? Connect your AI client and learn the skills.",
    to: "/setup",
    action: "Open setup",
  });
  lines.push({ text: "What is ResidentExpert?", to: "/about", action: "Read about it" });
  lines.push({ text: "How does a change get from a proposal to a verified page?", to: "/how-it-works", action: "See how it works" });
  if (data.review_before_publishing !== undefined)
    lines.push({
      text: data.review_before_publishing
        ? `Review before publishing is on, at the ${data.review_level} level.`
        : "Review before publishing is off. Nothing waits: every change goes live unverified.",
      to: "/settings",
      action: "Change settings",
    });

  return (
    <>
      <PageTitle>Hello, {me.name}</PageTitle>
      <ul className="divide-y divide-rule border-y border-rule">
        {lines.map((line) => (
          <li key={line.to} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-4">
            <span className="text-lg">{line.text}</span>
            <Link to={line.to} className="font-bold text-brand underline">
              {line.action}
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
