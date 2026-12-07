import type { ReactNode } from "react";
import { useMe } from "../auth";
import { Link } from "../router";
import { ServerSkills } from "../components/Skills";
import { Notice, PageTitle, Tag } from "../components/ui";

// The AI client registered in Keycloak for this expert. Keycloak refuses any other name or port.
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
        [me.connection]: {
          type: "http",
          url: `${window.location.origin}/mcp`,
          oauth: { clientId: CLIENT_ID, callbackPort: CALLBACK_PORT, scopes: "openid" },
        },
      },
    },
    null,
    2,
  );

  const team = me.team;
  const skills: { name: string; allowed: boolean; who: string; what: string; say: string[] }[] = [
    {
      name: "Propose",
      allowed: me.can_propose,
      who: "Contributors and up",
      what: `Hand ${team} a source or a correction. The server drafts the page changes, checks them, and tells you whether they went live or are waiting for a second person.`,
      say: [`Propose this to ${team}, titled “Tuesday sync”: (paste your notes)`, `What happened to my proposals to ${team}?`, "Withdraw proposal 4."],
    },
    {
      name: "Ask",
      allowed: me.can_read,
      who: "Everyone",
      what: `Ask ${team} a question. Answers come with the pages they came from, each marked verified or unverified.`,
      say: [`Ask ${team} how refunds work.`, `Ask ${team}, verified pages only: how do we escalate a priority ticket?`],
    },
    {
      name: "Review",
      allowed: me.can_approve,
      who: "Approvers",
      what: "See what is waiting and what no second person has checked. For anything long, the Review page here in the web app is easier, because it shows the changes beside the source.",
      say: [`What is waiting to go live in ${team}?`, "Show me proposal 3.", `Which of ${team}'s pages are unverified?`],
    },
    {
      name: "Publish",
      allowed: me.can_approve,
      who: "Approvers",
      what: "Let a waiting change go live, or verify a page that went live unverified. You can't publish your own proposal.",
      say: ["Publish proposal 3.", `Verify ${team}'s refunds page.`],
    },
    {
      name: "Reject",
      allowed: me.can_approve,
      who: "Approvers",
      what: "Turn a waiting change down. A reason is required, and the proposer sees it.",
      say: ["Reject proposal 3: the figure is wrong."],
    },
  ];

  return (
    <>
      <PageTitle>Setup</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        You use ResidentExpert from two places. Your AI client is where you ask questions and propose
        new knowledge. This web app is where you read the pages, track your proposals, and check
        each other's changes. You connect the client once, and every skill comes with it.
      </p>

      <Step n={1} title="Connect your AI client">
        <p className="mb-3">
          These steps are for the Claude desktop app, the client set up for this expert.
        </p>
        <ol className="mb-4 list-decimal space-y-2 pl-6">
          <li>
            Pick a folder to work in and save a file there named <Code>.mcp.json</Code> with this in it:
          </li>
        </ol>
        <pre className="mb-4 overflow-x-auto rounded-md border border-rule bg-surface p-4 text-[0.9375rem]">{config}</pre>
        <ol start={2} className="list-decimal space-y-2 pl-6">
          <li>Open the Claude desktop app and go to the <strong>Code</strong> tab.</li>
          <li>Start a new <strong>Local</strong> session in that folder.</li>
          <li>
            When it asks whether to use the <Code>{me.connection}</Code> server, approve it. It asks
            once per folder.
          </li>
        </ol>
        <p className="mt-3 text-muted">
          Leave the client name, port and scope as they are. Sign-in is refused from any other.
        </p>
        <p className="mt-3 text-muted">
          Your machine has to trust this expert's certificate first. If your browser showed a
          warning on the way here, ask whoever runs this expert for the certificate file.
        </p>
        <p className="mt-3">
          The connection is named <Code>{me.connection}</Code> so that “ask {team}” reaches this
          team's expert and nothing else. If you keep your own notes or a personal wiki in the same AI
          client, they stay separate: nothing moves from your notes to {team} unless you propose it.
        </p>
      </Step>

      <Step n={2} title="Sign in from the client">
        <ol className="list-decimal space-y-2 pl-6">
          <li>
            Click <strong>Connect</strong> on the <Code>{me.connection}</Code> card, or type{" "}
            <Code>/mcp</Code> in the message box and choose <Code>{me.connection}</Code>.
          </li>
          <li>
            Your browser opens the same sign-in page you used to get here. If it doesn't, the client
            prints a link to open. Sign in as yourself.
          </li>
          <li>Close the browser tab when it says you can. The server now shows as connected.</li>
        </ol>
        <p className="mt-3">Check it worked by asking:</p>
        <Say>Ask {team} who I am.</Say>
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
        <h3 className="mb-2 mt-8 text-lg font-bold">The skill that runs by itself</h3>
        <p className="mb-4">
          There are six skills. The five above are the ones you ask for. The sixth, the health check,
          runs by itself. Approvers and admins can ask what it found: “What did the last health check
          on {team} find?”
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
            Approvers find it under{" "}
            {me.can_approve ? <Link to="/review" className="text-brand underline">Review</Link> : "Review"}:
            waiting to go live, or live and unverified.
          </li>
        </ol>
      </Step>

      <Step n={5} title="If something goes wrong">
        <ul className="divide-y divide-rule border-y border-rule">
          {[
            ["/mcp is not recognized", "Type it inside a Local session in the Code tab. It does not work in a cloud chat."],
            [`${me.connection} isn't listed`, "The .mcp.json file is missing, or the session was started in a different folder."],
            ["“Awaiting approval”", "Start a new session in the folder and approve the server when it asks."],
            ["The app says “Couldn't sign in” and no browser opens", "The address in .mcp.json must start with https. Copy it again from step 1 and start a new session."],
            ["The app can't connect, or your browser warns the connection is not private", "Your machine doesn't trust this expert's certificate yet. Ask whoever runs it for the certificate file, install it, and reopen the app."],
            ["You asked Claude to connect and it said it can't", "Claude can't start the sign-in. You do, with Connect or /mcp."],
            ["You signed in, then the client said it couldn't sign in", "Ask an admin. The expert's sign-in service is running an older setup and needs a reset."],
            ["The sign-in page shows an error about the client or redirect", "The client name or port in .mcp.json was changed. Copy it again from step 1."],
            ["“You don't have permission”", "Your role doesn't allow it. Ask an admin to add you to the right group, then sign in again."],
            ["The client is signed in as the wrong person", "Sign out here first, then in /mcp clear the sign-in for this expert and authenticate again."],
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
          Your role is read-only, so you can ask but not propose. An admin can change that.
        </Notice>
      )}
    </>
  );
}
