// Small shared pieces. Kept plain so pages read as content, not as a kit of parts.
import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { Status } from "../api";

type Tone = "primary" | "plain" | "danger";

const BUTTON: Record<Tone, string> = {
  primary: "bg-brand text-white border-brand hover:bg-brand-deep",
  plain: "bg-surface text-ink border-rule hover:border-muted",
  danger: "bg-surface text-refused border-refused/40 hover:border-refused",
};

export function Button({ tone = "primary", className = "", ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { tone?: Tone }) {
  return (
    <button
      {...props}
      className={`rounded-md border px-4 py-2 font-bold disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON[tone]} ${className}`}
    />
  );
}

export function PageTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
      <h1 className="text-2xl font-bold">{children}</h1>
      {aside}
    </div>
  );
}

/** Verified or unverified, as a word with the matching colour. The margin rule carries it too. */
export function StatusWord({ status }: { status: Status }) {
  return status === "verified" ? (
    <span className="font-bold text-verified">Verified</span>
  ) : (
    <span className="font-bold text-unverified">Unverified</span>
  );
}

export const marginClass = (status: Status) =>
  status === "verified" ? "margin-verified" : "margin-unverified";

const TAG = {
  neutral: "border-rule text-muted",
  held: "border-held/30 bg-held-tint text-held",
  refused: "border-refused/30 bg-refused-tint text-refused",
  verified: "border-verified/30 bg-verified-tint text-verified",
  unverified: "border-unverified/30 bg-unverified-tint text-unverified",
};

export function Tag({ tone = "neutral", children }: { tone?: keyof typeof TAG; children: ReactNode }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded border px-1.5 text-sm ${TAG[tone]}`}>
      {children}
    </span>
  );
}

const NOTICE = {
  good: "border-verified/30 bg-verified-tint",
  wait: "border-held/30 bg-held-tint",
  warn: "border-unverified/30 bg-unverified-tint",
  bad: "border-refused/30 bg-refused-tint",
};

export function Notice({ tone, children }: { tone: keyof typeof NOTICE; children: ReactNode }) {
  return (
    <div role="status" className={`mb-5 rounded-md border px-4 py-3 ${NOTICE[tone]}`}>
      {children}
    </div>
  );
}

/** Shown while a page's data is on its way, or when loading it failed. */
export function Loading({ error }: { error: string | null }) {
  return error ? <Notice tone="bad">{error}</Notice> : <p className="text-muted">Loading…</p>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="border-l-3 border-rule py-1 pl-4 text-muted">{children}</p>;
}

export const when = (iso: string) => iso.slice(0, 16).replace("T", " ");
