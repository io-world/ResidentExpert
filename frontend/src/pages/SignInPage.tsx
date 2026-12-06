import { useRouter } from "../router";
import { Notice } from "../components/ui";

export function SignInPage() {
  const failed = new URLSearchParams(useRouter().search).get("signin") === "failed";
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <h1 className="mb-2 text-3xl font-bold text-brand">ResidentExpert</h1>
      <p className="knowledge mb-8 text-muted">
        What your team knows, written down and checked by the people who know it.
      </p>
      {failed && (
        <Notice tone="bad">
          Sign-in did not complete. Try again, and if it keeps happening, ask your admin to check the
          wiki server's log.
        </Notice>
      )}
      <p>
        <a
          href="/login"
          className="inline-block rounded-md border border-brand bg-brand px-5 py-2.5 font-bold text-white hover:bg-brand-deep"
        >
          Sign in
        </a>
      </p>
    </main>
  );
}
