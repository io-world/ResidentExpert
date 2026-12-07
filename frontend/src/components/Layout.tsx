import type { ReactNode } from "react";
import { useAuth, useMe } from "../auth";
import { Link, useRouter } from "../router";
import { Button } from "./ui";

/** The pages each role can reach. The server enforces this too; here it only shapes the menu. */
function useNav() {
  const me = useMe();
  const items: { to: string; label: string; heading?: string }[] = [{ to: "/pages", label: "Pages" }];
  if (me.can_propose) items.push({ to: "/mine", label: "My proposals" });
  if (me.can_approve) items.push({ to: "/review", label: "Review" });
  if (me.can_approve || me.is_admin) items.push({ to: "/health-check", label: "Health check" }, { to: "/audit", label: "Audit trail" }, { to: "/runs", label: "Run log" }, { to: "/report", label: "Report" });
  if (me.is_admin) items.push({ to: "/settings", label: "Settings" });
  // The explaining pages sit together under one heading, with About at the top.
  items.push(
    { to: "/about", label: "What it is", heading: "About" },
    { to: "/how-it-works", label: "How it works" },
    { to: "/setup", label: "Setup" },
    { to: "/abom", label: "ABOM" },
  );
  return items;
}

export function Layout({ children }: { children: ReactNode }) {
  const me = useMe();
  const { signOut } = useAuth();
  const { path } = useRouter();
  const nav = useNav();

  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
      {/* On a wide screen the menu stays put while the page scrolls, so the name and Sign out
          are always in view. If the menu is taller than the window, it scrolls on its own. */}
      <aside className="border-b border-rule bg-surface md:sticky md:top-0 md:flex md:h-screen md:flex-col md:self-start md:overflow-y-auto md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-5 py-4">
          <Link to="/" className="text-lg font-bold text-brand">
            ResidentExpert
            <span className="block text-sm font-normal text-muted">{me.team}'s expert</span>
          </Link>
          <span className="text-sm text-muted md:hidden">{me.name}</span>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:overflow-visible">
          {nav.map((item) => {
            // A proposal's changes view lives at /approvals/:id and belongs under Review.
            const active = path === item.to || path.startsWith(item.to + "/") ||
              (item.to === "/review" && path.startsWith("/approvals/"));
            const link = (
              <Link
                key={item.to}
                to={item.to}
                className={`whitespace-nowrap rounded-md px-3 py-2 ${
                  active ? "bg-brand-tint font-bold text-brand-deep" : "text-ink hover:bg-paper"
                }`}
              >
                {item.label}
              </Link>
            );
            if (!item.heading) return link;
            return [
              <p key={item.heading} className="hidden px-3 pb-1 pt-4 text-sm font-bold uppercase tracking-wide text-muted md:block">
                {item.heading}
              </p>,
              link,
            ];
          })}
        </nav>
        <div className="hidden border-t border-rule bg-surface px-5 py-4 md:sticky md:bottom-0 md:mt-auto md:block">
          <p className="font-bold">{me.name}</p>
          <p className="mb-3 text-sm text-muted">{me.roles.join(", ").replace("_", " ") || "No role yet"}</p>
          <Button tone="plain" onClick={signOut}>Sign out</Button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-5xl px-5 py-8 md:px-10">
        {me.sample && (
          <p className="mb-6 rounded-md border border-held/30 bg-held-tint px-4 py-2 text-[0.9375rem]">
            <strong>Sample data.</strong> Every person, page and source here is made up, to show how
            ResidentExpert works. Start without <code>sample</code> for a blank expert.
          </p>
        )}
        {children}
        <p className="mt-12 md:hidden">
          <Button tone="plain" onClick={signOut}>Sign out</Button>
        </p>
      </main>
    </div>
  );
}
