import type { ReactNode } from "react";
import { Link } from "../router";
import { KarpathyMap, ServerSkills, SKILLS } from "../components/Skills";
import { useMe } from "../auth";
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
  ["Reader", "Ask questions and browse the pages."],
  ["Contributor", "Everything a reader can do, plus propose sources and corrections."],
  ["Approver", "Everything a contributor can do, plus review, publish, reject, and verify."],
  ["Senior approver", "An approver whose own routine changes go live without waiting. Critical pages still need a second person."],
  ["Admin", "Sets how the expert is run: whether changes are reviewed before publishing, how strictly, and which page types are critical."],
];

export function AboutPage() {
  const { team } = useMe();
  return (
    <>
      <PageTitle>About ResidentExpert</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        Every team has one person who knows how everything works. ResidentExpert is that person as a
        shared system: what your team knows, written up and kept current by AI, and checked by the
        people on the team. This one is {team}'s expert.
      </p>

      <Part title="What it does">
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>Collects what the team knows.</strong> Meeting notes, process documents, decisions,
            and corrections go in as sources.
          </li>
          <li>
            <strong>Writes and maintains the pages for you.</strong> The AI turns each source into page
            updates and keeps a link back to where every fact came from. Nobody has to write pages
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
        <p className="mb-3">
          Someone proposes a source from their AI client. The server's AI drafts the page changes and
          checks them. Changes that matter more wait for a second person, who publishes or rejects
          them. The rest go live straight away, unverified, until an approver verifies them. Either
          way, every change gets a second person once.
        </p>
        <p>
          <Link to="/how-it-works" className="text-brand underline">How it works</Link> follows that
          path step by step, with a picture and an example.
        </p>
      </Part>

      <Part title="The six skills">
        <p className="mb-3">
          Everything ResidentExpert does is one of six skills. They are the same for every team and
          can't be edited.
        </p>
        <ul className="mb-6 divide-y divide-rule border-y border-rule">
          {SKILLS.map((skill) => (
            <li key={skill.name} className="grid gap-x-4 py-3 sm:grid-cols-[9rem_1fr]">
              <span className="font-bold">{skill.name}</span>
              <span>
                {skill.what} <span className="text-muted">{skill.who}.</span>
              </span>
            </li>
          ))}
        </ul>
        <p className="mb-5">
          You address them to the team by name: “ask {team},” “propose this to {team}.” That keeps
          this expert apart from any notes of your own.
        </p>
        <h3 className="mb-2 font-bold">More on the health check, and what happens behind Propose</h3>
        <ServerSkills
          runLog={
            <p>
              Every time the server runs a health check or ingest, the time and the result are written to the run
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
            <strong>This web app</strong> is where you read the pages, track your proposals, publish or reject
            waiting changes, and change settings.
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
          <strong>The pattern underneath.</strong> The way the pages work comes from Andrej Karpathy's
          "LLM Wiki". His idea is that an AI should build and maintain a lasting set of linked pages
          from your sources, so knowledge is worked out once and kept current, in place of searching
          the raw documents again for every question. His pattern keeps the original sources untouched,
          has the AI write the pages, and uses three commands: ingest, query, and lint.
        </p>
        <p className="mb-3">
          <strong>How his commands map to ours.</strong> If you know his pattern, or keep a personal
          wiki built on it, this is what each part is called here and what is different.
        </p>
        <div className="mb-4">
          <KarpathyMap />
        </div>
        <p className="mb-3">
          The names differ on purpose. Many people keep a personal wiki that uses ingest, query, and
          lint. Different words here mean an AI client holding both always knows which one you mean.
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
