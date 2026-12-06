import type { ReactNode } from "react";
import { useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Notice, PageTitle } from "./components/ui";
import { AuditPage, SettingsPage } from "./pages/AdminPages";
import { ApprovalListPage, ReviewPage, UnverifiedPage } from "./pages/ApprovalPages";
import { HomePage } from "./pages/HomePage";
import { MyProposalsPage, ProposePage } from "./pages/ProposePages";
import { SignInPage } from "./pages/SignInPage";
import { WikiPage, WikiReadPage } from "./pages/WikiPages";
import { Link, matchPath, useRouter } from "./router";

function route(path: string): ReactNode {
  if (path === "/") return <HomePage />;
  if (path === "/wiki") return <WikiPage />;
  if (path === "/wiki/page") return <WikiReadPage />;
  if (path === "/propose") return <ProposePage />;
  if (path === "/mine") return <MyProposalsPage />;
  if (path === "/approvals") return <ApprovalListPage />;
  const review = matchPath("/approvals/:id", path);
  if (review && /^\d+$/.test(review.id)) return <ReviewPage id={Number(review.id)} />;
  if (path === "/unverified") return <UnverifiedPage />;
  if (path === "/settings") return <SettingsPage />;
  if (path === "/audit") return <AuditPage />;
  return (
    <>
      <PageTitle>Page not found</PageTitle>
      <Notice tone="warn">
        There is nothing at this address. <Link to="/" className="underline">Go to the start page</Link>.
      </Notice>
    </>
  );
}

export default function App() {
  const { auth } = useAuth();
  const { path } = useRouter();
  if (auth.state === "loading") return <p className="p-8 text-muted">Loading…</p>;
  if (auth.state === "signed_out") return <SignInPage />;
  return <Layout>{route(path)}</Layout>;
}
