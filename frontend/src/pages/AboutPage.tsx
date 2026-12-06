import type { ReactNode } from "react";
import { Link } from "../router";
import { ServerSkills } from "../components/Skills";
import { PageTitle, StatusWord } from "../components/ui";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mb-10 max-w-[72ch]">
      <h2 className="mb-3 text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

const ROLES: [string, string][] = [
  ["Reader", "Ask questions and browse the wiki."],
  ["Contributor", "Everything a reader can do, plus propose sources and corrections."],
  ["Approver", "Everything a contributor can do, plus review, publish, reject, and verify."],
  ["Senior approver", "An approver whose own routine changes go live without waiting. Critical pages still need a second person."],
  ["Admin", "Sets how the wiki is run: whether changes are reviewed before publishing, how strictly, and which page types are critical."],
];

export function AboutPage() {
  return (
    <>
      <PageTitle>About ResidentExpert</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        Every team has one person who knows how everything works. ResidentExpert is that person as a
        shared system: a wiki of what your business unit knows, kept up to date by AI and checked by
        the people on the team.
      </p>

      <Part title="What it does">
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>Collects what the team knows.</strong> Meeting notes, process documents, decisions,
            and corrections go in as sources.
          </li>
          <li>
            <strong>Writes and maintains the pages for you.</strong> The AI turns each source into page
            updates and keeps a link back to where every fact came from. Nobody has to write wiki pages
            by hand.
          </li>
          <li>
            <strong>Answers questions from those pages.</strong> You ask from your own AI client and get
            an answer with the pages it came from.
          </li>
          <li>
            <strong>Keeps people in charge of what counts as true.</strong> A second person checks the
            changes that matter, and every page shows whether it has been checked.
          </li>
        </ul>
      </Part>

      <Part title="How knowledge gets in">
        <ol className="list-decimal space-y-2 pl-6">
          <li><strong>Propose.</strong> A contributor hands over a source from their AI client.</li>
          <li>
            <strong>Draft.</strong> The server's AI works out which pages to add or change. This step
            is the ingest skill.
          </li>
          <li>
            <strong>Check.</strong> Fixed rules run first, for example "a procedure page changed" or "an
            existing figure changed". Then the change is rated Low, Medium, or High.
          </li>
          <li>
            <strong>Hold or publish.</strong> Higher-impact changes wait in the approval list for a
            second person. The rest go live right away, marked unverified.
          </li>
          <li><strong>Verify.</strong> An approver reads what went live and marks it verified.</li>
        </ol>
        <p className="mt-3">
          Nobody can approve their own proposal. That is the two-person rule, and it applies to everyone.
        </p>
      </Part>

      <Part title="The six skills">
        <p className="mb-3">
          Everything ResidentExpert does is one of six skills. They are the same in every business
          unit and can't be edited.
        </p>
        <h3 className="mb-2 font-bold">Skills you use</h3>
        <ul className="mb-5 list-disc space-y-2 pl-6">
          <li><strong>Query.</strong> Ask a question and get an answer with the pages it came from.</li>
          <li><strong>Propose.</strong> Hand over a source or a correction.</li>
          <li><strong>Review.</strong> See a waiting change beside its source, with why it was held.</li>
          <li>
            <strong>Publish or reject.</strong> Decide on a waiting change, or verify one that went
            live unverified.
          </li>
        </ul>
        <h3 className="mb-2 font-bold">Skills the server runs for you</h3>
        <ServerSkills
          runLog={
            <p>
              Every time the server runs one of these, the time and the result are written to the run
              log, which approvers and admins can read.
            </p>
          }
        />
      </Part>

      <Part title="Verified and unverified">
        <p className="mb-3">
          Every page carries one of two labels.
        </p>
        <ul className="list-disc space-y-2 pl-6">
          <li><StatusWord status="verified" />: a second person has checked the current content.</li>
          <li>
            <StatusWord status="unverified" />: the content is live but no second person has checked it
            yet. It is usable, and labeled so you can decide how much to rely on it.
          </li>
        </ul>
        <p className="mt-3">
          When a mistake would reach a customer, ask your AI client to answer from verified pages only.
        </p>
      </Part>

      <Part title="Who does what">
        <ul className="divide-y divide-rule border-y border-rule">
          {ROLES.map(([role, can]) => (
            <li key={role} className="py-3">
              <span className="font-bold">{role}.</span> {can}
            </li>
          ))}
        </ul>
        <p className="mt-3 text-muted">Your own role is shown under your name in the menu.</p>
      </Part>

      <Part title="Where you use it">
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>Your AI client</strong> is where you ask questions and propose.{" "}
            <Link to="/setup" className="text-brand underline">Setup</Link> shows how to connect it.
          </li>
          <li>
            <strong>This web app</strong> is where you read the wiki, track your proposals, work the
            approval list, and change settings.
          </li>
        </ul>
      </Part>

      <Part title="What it is not">
        <ul className="list-disc space-y-2 pl-6">
          <li>It is not a place to write pages by hand. You give it sources and it writes the pages.</li>
          <li>
            It does not act on its own. It holds the knowledge. What you do with an answer, such as
            drafting a customer reply, happens in your own AI client under your own login.
          </li>
          <li>It is not shared across teams. Each business unit has its own, with its own sign-in.</li>
        </ul>
      </Part>

      <Part title="Where it comes from">
        <p className="mb-3">
          <strong>The framework.</strong> ResidentExpert is built on the Agentic Business Operating
          Model (ABOM), a framework for how a business runs with AI in it. ABOM is the framework.
          ResidentExpert is the working proof.{" "}
          <Link to="/abom" className="text-brand underline">Read about ABOM</Link>
        </p>
        <p className="mb-3">
          <strong>The wiki pattern.</strong> The way the wiki works comes from Andrej Karpathy's "LLM
          Wiki". His idea is that an AI should build and maintain a lasting set of linked pages from
          your sources, so knowledge is worked out once and kept current, in place of searching the raw
          documents again for every question. His pattern keeps the original sources untouched, has the
          AI write the pages, and uses three actions: ingest a source, query the wiki, and lint it for
          problems. ResidentExpert keeps all of that.
        </p>
        <p className="mb-3">
          <strong>What ResidentExpert adds.</strong> Karpathy's pattern is written for one person and
          their own notes. ResidentExpert makes it work for a team: sign-in and roles, a second person
          checking the changes that matter, verified and unverified labels, and a record of every
          decision.
        </p>
        <p className="text-muted">
          Source: Andrej Karpathy, "LLM Wiki" (llm-wiki.md), GitHub Gist.{" "}
          <a
            href="https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f"
            target="_blank" rel="noreferrer" className="text-brand underline"
          >
            gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
          </a>
        </p>
      </Part>
    </>
  );
}
