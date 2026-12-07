import type { ReactNode } from "react";
import { useMe } from "../auth";
import { Link } from "../router";
import { PageTitle, Tag } from "../components/ui";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mb-10 max-w-[72ch]">
      <h2 className="mb-3 text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

/** One box in the picture of the workflow. */
function Box({ who, title, children, tone = "plain" }: {
  who: string; title: string; children: ReactNode; tone?: "plain" | "wait" | "live" | "done" | "no";
}) {
  const edge = {
    plain: "border-rule",
    wait: "border-held/40 bg-held-tint",
    live: "border-unverified/40 bg-unverified-tint",
    done: "border-verified/40 bg-verified-tint",
    no: "border-refused/40 bg-refused-tint",
  }[tone];
  return (
    <div className={`rounded-md border bg-surface px-4 py-3 ${edge}`}>
      <p className="text-sm text-muted">{who}</p>
      <p className="font-bold">{title}</p>
      <p className="text-[0.9375rem]">{children}</p>
    </div>
  );
}

const Down = () => <p aria-hidden="true" className="py-1 text-center text-muted">↓</p>;

/** The workflow as a picture: one path down to the check, then two lanes. */
function Picture() {
  return (
    <div className="mb-4 max-w-[46rem]">
      <ol className="list-none">
        <li>
          <Box who="A contributor, in their AI client" title="1. Propose">
            Hands over a source: meeting notes, a document, a correction.
          </Box>
          <Down />
        </li>
        <li>
          <Box who="The server" title="2. Draft">
            Its AI works out which pages to add or change, and keeps a link back to the source.
          </Box>
          <Down />
        </li>
        <li>
          <Box who="The server" title="3. Check">
            Fixed rules run first. Then the change is rated Low, Medium, or High.
          </Box>
          <p aria-hidden="true" className="grid grid-cols-2 py-1 text-center text-muted">
            <span>↓ matters more</span>
            <span>↓ routine</span>
          </p>
        </li>
        <li className="grid grid-cols-2 gap-3">
          <div>
            <Box who="Nobody can read it yet" title="4a. Waiting" tone="wait">
              It waits for a second person.
            </Box>
            <Down />
            <Box who="An approver, under Review" title="5a. Publish or reject">
              Reads the change beside its source and decides.
            </Box>
            <p aria-hidden="true" className="grid grid-cols-2 py-1 text-center text-muted">
              <span>↓ publish</span>
              <span>↓ reject</span>
            </p>
            <div className="grid grid-cols-2 gap-3">
              <Box who="Result" title="Live, verified" tone="done">Checked before it went live.</Box>
              <Box who="Result" title="Rejected" tone="no">Never goes live. The proposer sees why.</Box>
            </div>
          </div>
          <div>
            <Box who="Anyone can read it" title="4b. Live, unverified" tone="live">
              It goes live straight away, labeled unverified.
            </Box>
            <Down />
            <Box who="An approver, under Review" title="5b. Verify">
              Reads the live page and confirms it is right.
            </Box>
            <Down />
            <Box who="Result" title="Live, verified" tone="done">Checked after it went live.</Box>
          </div>
        </li>
      </ol>
      <p className="mt-3 text-muted">
        Either way, every change gets a second person once: before it goes live, or after.
      </p>
    </div>
  );
}

const WORDS: { tone: "held" | "unverified" | "verified" | "refused" | "neutral"; word: string; means: string }[] = [
  { tone: "held", word: "Waiting", means: "Proposed, not live. Nobody can read it until an approver publishes it." },
  { tone: "unverified", word: "Live, unverified", means: "Anyone can read it. No second person has checked it yet." },
  { tone: "verified", word: "Live, verified", means: "Anyone can read it, and a second person has checked it." },
  { tone: "refused", word: "Rejected", means: "An approver turned it down, with a reason. It never went live." },
  { tone: "neutral", word: "Withdrawn", means: "The proposer took it back while it was still waiting." },
];

export function HowItWorksPage() {
  const me = useMe();
  const team = me.team;
  return (
    <>
      <PageTitle>How it works</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        One path carries every piece of knowledge into {team}'s expert. Someone proposes it, the
        server drafts and checks it, and a second person confirms it. This page follows that path
        from start to finish.
      </p>

      <Part title="The path a change takes">
        <Picture />
      </Part>

      <Part title="What decides whether a change waits">
        <p className="mb-3">Three things, in this order.</p>
        <ol className="list-decimal space-y-3 pl-6">
          <li>
            <strong>Is review before publishing on?</strong> If an admin has switched it off, nothing
            waits. Every change goes live unverified, and approvers verify afterwards.
          </li>
          <li>
            <strong>Did a fixed rule fire?</strong> Some changes always wait, whatever their rating: a
            change to a critical page type such as a procedure or a decision, a changed figure, removed
            text, a change that touches many pages at once, a watch word, or a source that reads like
            instructions to the AI.
          </li>
          <li>
            <strong>How does the rating compare with the review level?</strong> The admin picks one
            level:
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li><strong>Cautious:</strong> every change waits.</li>
              <li><strong>Balanced:</strong> Medium and High wait. Low goes live unverified.</li>
              <li><strong>Flexible:</strong> only High waits. The rest go live unverified.</li>
            </ul>
          </li>
        </ol>
        <p className="mt-3">
          When a change waits, the reason is shown to the proposer and to the approver.
          {me.is_admin && (
            <>
              {" "}You set all three under{" "}
              <Link to="/settings" className="text-brand underline">Settings</Link>.
            </>
          )}
        </p>
      </Part>

      <Part title="The words for where a change stands">
        <ul className="divide-y divide-rule border-y border-rule">
          {WORDS.map((row) => (
            <li key={row.word} className="grid gap-x-4 gap-y-1 py-3 sm:grid-cols-[10rem_1fr]">
              <span><Tag tone={row.tone}>{row.word}</Tag></span>
              <span>{row.means}</span>
            </li>
          ))}
        </ul>
        <p className="mt-3">
          Two questions sit under these words. Is it live? And has a second person checked it? A
          waiting change is neither. A verified page is both.
        </p>
      </Part>

      <Part title="An example, start to finish">
        <ol className="list-decimal space-y-3 pl-6">
          <li>
            <strong>Maria, a contributor,</strong> tells her AI client: “Propose this to {team}, titled
            ‘Tuesday sync’: priority tickets get a first reply within two hours.”
          </li>
          <li>
            <strong>The server</strong> drafts a page change and rates it Low. The review level is
            Balanced, so it goes live unverified. Maria is told so straight away.
          </li>
          <li>
            <strong>Jon, an approver,</strong> opens Review in the web app, finds the page under “Live,
            unverified,” reads it, and verifies it. It is now live and verified.
          </li>
          <li>
            <strong>Ada, an admin,</strong> sets the review level to Cautious.
          </li>
          <li>
            <strong>Maria</strong> proposes again. This time the change waits, and nobody can read it.
          </li>
          <li>
            <strong>Jon</strong> finds it under “Waiting to go live,” reads the change beside its
            source, and publishes it. It goes live verified, with his name on it. Had he rejected it,
            Maria would have seen his reason and the change would never have gone live.
          </li>
        </ol>
      </Part>

      <Part title="The rules that always hold">
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>Two people.</strong> Nobody can publish or verify their own proposal.
          </li>
          <li>
            <strong>Verified means a person read it.</strong> No setting makes a change verified by
            itself.
          </li>
          <li>
            <strong>Rejecting needs a reason,</strong> and the proposer sees it.
          </li>
          <li>
            <strong>Skip the wait.</strong> A senior approver's own routine changes can go live without
            waiting. They are still unverified until another approver verifies them, and changes to
            critical pages still wait.
          </li>
          <li>
            <strong>Everything is recorded.</strong> Who proposed, who published, rejected, or verified,
            and every settings change, in the audit trail.
          </li>
        </ul>
      </Part>

      <Part title="After a change is live">
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>A quick health check runs</strong> each time a change goes live. It looks for
            broken links, missing sources, and similar problems on the pages that changed.
          </li>
          <li>
            <strong>A full health check runs on a schedule</strong> across every page. It also looks
            for pages nothing links to, stale pages, and contradictions.
          </li>
          <li>
            <strong>People ask.</strong> Anyone on the team can ask {team} from their AI client. Answers
            name the pages they came from and say whether each is verified.
          </li>
        </ul>
      </Part>

      <Part title="Who does what, and where">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-rule">
                <th className="py-2 pr-4">Step</th>
                <th className="py-2 pr-4">Who</th>
                <th className="py-2">Where</th>
              </tr>
            </thead>
            <tbody className="[&_td]:border-b [&_td]:border-rule [&_td]:py-2 [&_td]:pr-4 [&_td]:align-top">
              <tr><td>Propose, withdraw</td><td>Contributors and up</td><td>AI client</td></tr>
              <tr><td>Track your proposals</td><td>Contributors and up</td><td>Web app, My proposals; or AI client</td></tr>
              <tr><td>Publish, reject, verify</td><td>Approvers</td><td>Web app, Review; or AI client</td></tr>
              <tr><td>Ask, read pages</td><td>Everyone</td><td>AI client; or web app, Pages</td></tr>
              <tr><td>Read health check results</td><td>Approvers and admins</td><td>Web app, Health check</td></tr>
              <tr><td>Set the review rules</td><td>Admins</td><td>Web app, Settings</td></tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3">
          To connect your AI client, see{" "}
          <Link to="/setup" className="text-brand underline">Setup</Link>. For what ResidentExpert is
          and where it comes from, see{" "}
          <Link to="/about" className="text-brand underline">What it is</Link>.
        </p>
      </Part>
    </>
  );
}
