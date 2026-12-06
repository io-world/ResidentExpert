import type { ReactNode } from "react";
import { Link } from "../router";
import { PageTitle } from "../components/ui";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mb-10 max-w-[72ch]">
      <h2 className="mb-3 text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

const LAYERS: { name: string; role: string; what: string; here: string }[] = [
  {
    name: "An agent for each business unit",
    role: "Where the work gets done",
    what: "Each team's knowledge, ways of working, and judgment are encoded into an agent that the team owns. It sits on top of the existing org structure. Ownership stays with the people who know the domain best.",
    here: "ResidentExpert is the knowledge half of this layer for one business unit.",
  },
  {
    name: "The agent mesh",
    role: "How the agents connect",
    what: "An explicit map of how the agents talk to each other. Some connections carry work between peer teams, such as Sales to Engineering. Others carry disputes up to whoever has authority over both sides.",
    here: "Not built. Each ResidentExpert stands alone today.",
  },
  {
    name: "The digital twin",
    role: "Trying things before they happen",
    what: "Once the mesh is written down, it is also a model of the business you can run as a what-if. “What happens if Sales commits to a date Engineering can't hit?” becomes something you can test in advance.",
    here: "Not built.",
  },
  {
    name: "AI-Ops",
    role: "Keeping it healthy",
    what: "The function that looks after the agents: whether they are running, what they cost, and whether they have drifted. That includes agents quietly enforcing last year's strategy after the strategy has changed.",
    here: "Not built. The audit trail and the verified labels here are early pieces of it.",
  },
];

export function AbomPage() {
  return (
    <>
      <PageTitle>About ABOM</PageTitle>
      <p className="mb-8 max-w-[72ch] text-lg">
        ABOM stands for the Agentic Business Operating Model. It starts from one question: once AI
        works, what does everyone's job become?
      </p>

      <Part title="The answer in one paragraph">
        <p>
          Every business unit owns and looks after its own AI agent. The team's job shifts from doing
          the work to stewarding the agent that does the work: keeping it correct, current, and in line
          with where the team is heading. This is a change in what roles are, not a plan to cut
          headcount. The agent becomes a member of the team, and the team is responsible for it.
        </p>
      </Part>

      <Part title="What a team's agent holds">
        <p className="mb-3">
          More than a set of automated steps. It holds how the team operates: what it knows, how it
          decides, what it is responsible for, and its judgment. When another team's agent asks it
          something, it should answer the way the team would.
        </p>
        <ul className="list-disc space-y-2 pl-6">
          <li>
            <strong>One or two stewards</strong> in each team keep that encoding current. They know the
            domain from the inside and can think in systems.
          </li>
          <li>
            <strong>Everyone else teaches it</strong> by answering the questions it can't answer yet.
          </li>
        </ul>
      </Part>

      <Part title="The four layers">
        <ol className="divide-y divide-rule border-y border-rule">
          {LAYERS.map((layer, index) => (
            <li key={layer.name} className="py-4">
              <p className="mb-1">
                <span className="mr-2 text-muted">{index + 1}.</span>
                <span className="text-lg font-bold">{layer.name}</span>
                <span className="ml-2 text-muted">{layer.role}</span>
              </p>
              <p className="mb-1">{layer.what}</p>
              <p className="text-muted">In this product: {layer.here}</p>
            </li>
          ))}
        </ol>
      </Part>

      <Part title="How an agent gets its judgment">
        <p className="mb-3">
          It doesn't arrive with judgment. It builds it up, the way a new hire does.
        </p>
        <ol className="list-decimal space-y-2 pl-6">
          <li>The agent acts on its own when it is confident.</li>
          <li>When it isn't, it asks its people.</li>
          <li>Their answer is recorded, so it doesn't need to ask that kind of question again.</li>
        </ol>
        <p className="mt-3">
          A question passed up to a person is the system learning, not the system failing. How often an
          agent has to ask is the measure of how mature it is: high and falling when it is new, low and
          steady when it is established. A sudden rise is an early sign that something in the business
          has changed.
        </p>
        <p className="mt-3">
          People stay the source of truth. ABOM saves their rulings so they are only asked about what
          is new.
        </p>
      </Part>

      <Part title="Checking the agents">
        <p>
          Quality checking moves from testing a product now and then to watching the business all the
          time. Two things are checked: that each agent is running and its handoffs arrive intact, and
          that each agent judges well. An agent that says it is 90% sure should be right about 90% of
          the time.
        </p>
      </Part>

      <Part title="When the org chart changes">
        <p>
          Under ABOM, merging or closing a team is treated the way engineers treat tidying up code. It
          shows that the team's function was taken on by a better-placed agent, or was never clearly
          defined. The organization is expected to move toward its true shape over time.
        </p>
      </Part>

      <Part title="Where ResidentExpert fits">
        <p className="mb-3">
          ABOM is the framework. ResidentExpert is the first working piece of it: the knowledge of one
          business unit, written by AI, checked by the team, with a record of who approved what. It
          covers the first layer for a single team. The mesh, the digital twin, and AI-Ops come later.
        </p>
        <p>
          <Link to="/about" className="text-brand underline">Read about ResidentExpert</Link>
        </p>
      </Part>
    </>
  );
}
