import type { ReactNode } from "react";
import { useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Notice, PageTitle } from "./components/ui";
import { AbomPage } from "./pages/AbomPage";
import { AboutPage } from "./pages/AboutPage";
import { AuditPage, SettingsPage } from "./pages/AdminPages";
import { ReviewListPage, ReviewPage } from "./pages/ApprovalPages";
import { HomePage } from "./pages/HomePage";
import { HowItWorksPage } from "./pages/HowItWorksPage";
import { LintPage } from "./pages/LintPage";
import { ReportPage } from "./pages/ReportPage";
import { RunLogPage } from "./pages/RunLogPage";
import { MyProposalsPage } from "./pages/MyProposalsPage";
import { SetupPage } from "./pages/SetupPage";
import { SignInPage } from "./pages/SignInPage";
import { WikiPage, WikiReadPage } from "./pages/WikiPages";
import { Link, matchPath, useRouter } from "./router";

function route(path: string): ReactNode {
  if (path === "/") return <HomePage />;
  if (path === "/pages") return <WikiPage />;
  if (path === "/pages/read") return <WikiReadPage />;
  if (path === "/mine") return <MyProposalsPage />;
  // /approvals, /unverified and /check are older addresses of this page; old links still land here.
  if (path === "/review" || path === "/check" || path === "/approvals" || path === "/unverified") return <ReviewListPage />;
  const review = matchPath("/approvals/:id", path);
  if (review && /^\d+$/.test(review.id)) return <ReviewPage id={Number(review.id)} />;
  if (path === "/settings") return <SettingsPage />;
  if (path === "/audit") return <AuditPage />;
  if (path === "/health-check") return <LintPage />;
  if (path === "/runs") return <RunLogPage />;
  if (path === "/report") return <ReportPage />;
  if (path === "/setup") return <SetupPage />;
  if (path === "/about") return <AboutPage />;
  if (path === "/how-it-works") return <HowItWorksPage />;
  if (path === "/abom") return <AbomPage />;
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
