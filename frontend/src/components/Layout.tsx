import type { ReactNode } from "react";
import { useAuth, useMe } from "../auth";
import { Link, useRouter } from "../router";
import { Button } from "./ui";

/** The pages each role can reach. The server enforces this too; here it only shapes the menu. */
function useNav() {
  const me = useMe();
  const items: { to: string; label: string }[] = [{ to: "/wiki", label: "Wiki" }];
  if (me.can_propose) items.push({ to: "/mine", label: "My proposals" });
  if (me.can_approve) items.push({ to: "/approvals", label: "Approval list" }, { to: "/unverified", label: "Unverified" });
  if (me.can_approve || me.is_admin) items.push({ to: "/lint", label: "Lint" }, { to: "/audit", label: "Audit trail" }, { to: "/runs", label: "Run log" });
  if (me.is_admin) items.push({ to: "/settings", label: "Settings" });
  items.push({ to: "/setup", label: "Setup" }, { to: "/about", label: "About" }, { to: "/abom", label: "About ABOM" });
  return items;
}

export function Layout({ children }: { children: ReactNode }) {
  const me = useMe();
  const { signOut } = useAuth();
  const { path } = useRouter();
  const nav = useNav();

  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
      <aside className="border-b border-rule bg-surface md:flex md:min-h-screen md:flex-col md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-5 py-4">
          <Link to="/" className="text-lg font-bold text-brand">
            ResidentExpert
          </Link>
          <span className="text-sm text-muted md:hidden">{me.name}</span>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:overflow-visible">
          {nav.map((item) => {
            const active = path === item.to || path.startsWith(item.to + "/");
            return (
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
          })}
        </nav>
        <div className="hidden border-t border-rule px-5 py-4 md:mt-auto md:block">
          <p className="font-bold">{me.name}</p>
          <p className="mb-3 text-sm text-muted">{me.roles.join(", ").replace("_", " ") || "No role yet"}</p>
          <Button tone="plain" onClick={signOut}>Sign out</Button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-5xl px-5 py-8 md:px-10">
        {children}
        <p className="mt-12 md:hidden">
          <Button tone="plain" onClick={signOut}>Sign out</Button>
        </p>
      </main>
    </div>
  );
}
