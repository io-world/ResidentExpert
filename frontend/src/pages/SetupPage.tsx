import type { ReactNode } from "react";
import { useMe } from "../auth";
import { Link } from "../router";
import { ServerSkills } from "../components/Skills";
import { Notice, PageTitle, Tag } from "../components/ui";

// The AI client registered in Keycloak for this wiki. Keycloak refuses any other name or port.
const CLIENT_ID = "claude-code";
const CALLBACK_PORT = 9876;

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="mb-10 max-w-[72ch]">
      <h2 className="mb-3 text-xl font-bold">
        <span className="mr-2 text-muted">{n}.</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

const Say = ({ children }: { children: ReactNode }) => (
  <p className="my-2 border-l-3 border-brand py-1 pl-4 font-serif text-[1.0625rem]">{children}</p>
);

const Code = ({ children }: { children: ReactNode }) => (
  <code className="rounded bg-paper px-1 py-0.5 text-[0.9375rem]">{children}</code>
);

export function SetupPage() {
  const me = useMe();
  const config = JSON.stringify(
    {
      mcpServers: {
        "resident-expert": {
          type: "http",
          url: `${window.location.origin}/mcp`,
          oauth: { clientId: CLIENT_ID, callbackPort: CALLBACK_PORT },
        },
      },
    },
    null,
    2,
  );

  const skills: { name: string; allowed: boolean; who: string; what: string; say: string[] }[] = [
    {
      name: "Query",
      allowed: me.can_read,
      who: "Everyone",
      what: "Ask the wiki a question. Answers come with the pages they came from, each marked verified or unverified.",
      say: ["What does the wiki say about refunds?", "Answer from verified pages only: how do we escalate a priority ticket?"],
    },
    {
      name: "Propose",
      allowed: me.can_propose,
      who: "Contributors and up",
      what: "Hand the wiki a source or a correction. The server drafts the page changes, checks them, and tells you whether they went live or are waiting for a second person.",
      say: ["Propose this to the wiki, titled “Tuesday support sync”: (paste your notes)", "What happened to my proposals?", "Withdraw proposal 4."],
    },
    {
      name: "Review",
      allowed: me.can_approve,
      who: "Approvers",
      what: "See what is waiting and what no second person has checked. For anything long, the approval list here in the web app is easier, because it shows the changes beside the source.",
      say: ["Show me the approval list.", "Show me proposal 3.", "Which pages are unverified?"],
    },
    {
      name: "Publish or reject",
      allowed: me.can_approve,
      who: "Approvers",
      what: "Decide on a waiting change, or verify a page that went live unverified. You can't approve your own proposal.",
      say: ["Publish proposal 3.", "Reject proposal 3: the figure is wrong.", "Verify the refunds page."],
    },
  ];

  return (
    <>
      <PageTitle>Setup</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        You use ResidentExpert from two places. Your AI client is where you ask questions and propose
        new knowledge. This web app is where you read the wiki, track your proposals, and approve
        changes. You connect the client once, and every skill comes with it.
      </p>

      <Step n={1} title="Connect your AI client">
        <p className="mb-3">
          These steps are for Claude Code in the Claude desktop app, the client set up for this wiki.
        </p>
        <ol className="mb-4 list-decimal space-y-2 pl-6">
          <li>
            Pick a folder to work in and save a file there named <Code>.mcp.json</Code> with this in it:
          </li>
        </ol>
        <pre className="mb-4 overflow-x-auto rounded-md border border-rule bg-surface p-4 text-[0.9375rem]">{config}</pre>
        <ol start={2} className="list-decimal space-y-2 pl-6">
          <li>Open the Claude desktop app and go to the <strong>Code</strong> tab.</li>
          <li>Start a <strong>Local</strong> session in that folder.</li>
          <li>When it asks whether to use the <Code>resident-expert</Code> server, approve it.</li>
        </ol>
        <p className="mt-3 text-muted">
          Leave the client name and port as they are. Sign-in is refused from any other.
        </p>
      </Step>

      <Step n={2} title="Sign in from the client">
        <ol className="list-decimal space-y-2 pl-6">
          <li>In the session, type <Code>/mcp</Code>.</li>
          <li>Choose <Code>resident-expert</Code> and authenticate.</li>
          <li>Your browser opens the same sign-in page you used to get here. Sign in as yourself.</li>
          <li>Close the browser tab when it says you can. The server now shows as connected.</li>
        </ol>
        <p className="mt-3">Check it worked by asking:</p>
        <Say>Use resident-expert to tell me who I am.</Say>
        <p>It should answer with your name and role, the same ones shown in this app.</p>
      </Step>

      <Step n={3} title="Use the skills">
        <p className="mb-4">
          There is nothing to install for each skill. What you can use depends on your role, and the
          server checks it on every request.
        </p>
        <h3 className="mb-2 text-lg font-bold">Skills you use</h3>
        <ul className="divide-y divide-rule border-y border-rule">
          {skills.map((skill) => (
            <li key={skill.name} className="py-4">
              <p className="mb-1">
                <span className="mr-2 text-lg font-bold">{skill.name}</span>
                {skill.allowed ? <Tag tone="verified">You can use this</Tag> : <Tag>{skill.who} only</Tag>}
              </p>
              <p className="mb-1">{skill.what}</p>
              {skill.say.map((line) => <Say key={line}>{line}</Say>)}
            </li>
          ))}
        </ul>
        <h3 className="mb-2 mt-8 text-lg font-bold">Skills the server runs for you</h3>
        <p className="mb-4">
          There are six core skills. The four above are the ones you ask for. These two run on the
          server by themselves.
        </p>
        <ServerSkills
          runLog={
            me.can_approve || me.is_admin ? (
              <p>
                Every run is recorded with its time and result in the{" "}
                <Link to="/runs" className="text-brand underline">Run log</Link>.
              </p>
            ) : (
              <p>Every run is recorded with its time and result. Approvers and admins can see the run log.</p>
            )
          }
        />
      </Step>

      <Step n={4} title="What happens to a proposal">
        <ol className="list-decimal space-y-2 pl-6">
          <li>You propose from your AI client.</li>
          <li>The server drafts the page changes, runs the rules, and rates the change Low, Medium, or High.</li>
          <li>
            Depending on the review level, it goes live marked unverified or waits for a second person.
            The client tells you which, and why.
          </li>
          <li>
            Track it under{" "}
            {me.can_propose ? <Link to="/mine" className="text-brand underline">My proposals</Link> : "My proposals"}.
            Approvers handle it in the{" "}
            {me.can_approve ? <Link to="/approvals" className="text-brand underline">Approval list</Link> : "Approval list"}{" "}
            or under{" "}
            {me.can_approve ? <Link to="/unverified" className="text-brand underline">Unverified</Link> : "Unverified"}.
          </li>
        </ol>
      </Step>

      <Step n={5} title="If something goes wrong">
        <ul className="divide-y divide-rule border-y border-rule">
          {[
            ["/mcp is not recognized", "It only works inside a Local session in the Code tab, not in Terminal or a cloud chat."],
            ["resident-expert isn't listed", "The .mcp.json file is missing, or the session was started in a different folder."],
            ["The sign-in page shows an error about the client or redirect", "The client name or port in .mcp.json was changed. Copy it again from step 1."],
            ["“You don't have permission”", "Your role doesn't allow it. Ask an admin to add you to the right group, then sign in again."],
            ["The client is signed in as the wrong person", "Sign out here first, then in /mcp clear the sign-in for resident-expert and authenticate again."],
          ].map(([problem, fix]) => (
            <li key={problem} className="py-3">
              <p className="font-bold">{problem}</p>
              <p>{fix}</p>
            </li>
          ))}
        </ul>
      </Step>

      {!me.can_propose && (
        <Notice tone="warn">
          Your role is read-only, so you can query but not propose. An admin can change that.
        </Notice>
      )}
    </>
  );
}
