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
  if (data.waiting_for_approval !== undefined)
    lines.push({
      text: `${plural(data.waiting_for_approval, "change is", "changes are")} waiting for approval.`,
      to: "/approvals",
      action: "Open the approval list",
    });
  if (data.unverified_pages !== undefined)
    lines.push({
      text: `${plural(data.unverified_pages, "page has", "pages have")} content no second person has checked.`,
      to: "/unverified",
      action: "Review unverified pages",
    });
  lines.push({
    text: `The wiki holds ${plural(data.total_pages, "page", "pages")}.`,
    to: "/wiki",
    action: "Browse the wiki",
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
  if (data.review_before_publishing !== undefined)
    lines.push({
      text: data.review_before_publishing
        ? `Review before publishing is on, at the ${data.review_level} level.`
        : "Review before publishing is off. Nothing is held for a second person.",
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
