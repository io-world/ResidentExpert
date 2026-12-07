import { useEffect, useState, type FormEvent } from "react";
import { api, type LintSchedule, type ReviewLevel, type Settings } from "../api";
import { useLoad } from "../auth";
import { Button, Empty, Loading, Notice, PageTitle, when } from "../components/ui";

const LEVELS: Record<ReviewLevel, string> = {
  cautious: "Every change waits for a second person.",
  balanced: "Changes rated Medium or High wait. Low goes live as unverified.",
  flexible: "Only changes rated High wait. The rest go live as unverified.",
};

const SCHEDULES: Record<LintSchedule, string> = {
  off: "The full health check never runs by itself. An approver or admin can still run it from the Health check page.",
  daily: "Once a day. Suits a busy team; costs the most when the AI checks are on.",
  weekly: "Once a week.",
  monthly: "Once a month. Suits a small or slow-moving team.",
};

/** Marks the choice a setting starts with. */
const Default = () => <span className="font-normal text-muted"> (default)</span>;

export function SettingsPage() {
  const { data, error } = useLoad(api.settings);
  const [form, setForm] = useState<Settings | null>(null);
  const [words, setWords] = useState("");
  const [saved, setSaved] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (data) {
      setForm(data.settings);
      setWords(data.settings.watch_words.join(", "));
    }
  }, [data]);

  if (!data || !form) return <Loading error={error} />;
  const set = (changes: Partial<Settings>) => {
    setForm({ ...form, ...changes });
    setSaved(false);
  };
  const on = form.review_before_publishing;
  const defaults = data.defaults;

  const save = (event: FormEvent) => {
    event.preventDefault();
    setProblem(null);
    const watch_words = words.split(",").map((word) => word.trim()).filter(Boolean);
    api.saveSettings({ ...form, watch_words }).then(
      (view) => {
        setForm(view.settings);
        setSaved(true);
      },
      (failure: Error) => setProblem(failure.message),
    );
  };

  return (
    <form onSubmit={save} className="max-w-3xl">
      <PageTitle>Settings</PageTitle>
      {saved && <Notice tone="good">Settings saved.</Notice>}
      {problem && <Notice tone="bad">{problem}</Notice>}

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Review</legend>
        <p className="mb-2 font-bold">Review before publishing</p>
        {([
          [true, "On", "Changes that matter wait for a second person before they go live. The review level below decides which ones."],
          [false, "Off", "Nothing waits. Every change goes live right away, marked unverified. Rules and ratings are still recorded."],
        ] as const).map(([value, label, meaning]) => (
          <label key={label} className="mb-2 flex items-start gap-3">
            <input
              type="radio" name="review" checked={on === value}
              onChange={() => set({ review_before_publishing: value })} className="mt-1.5 size-4 accent-brand"
            />
            <span>
              <span className="font-bold">
                {label}
                {defaults.review_before_publishing === value && <Default />}
              </span>
              <span className="block text-muted">{meaning}</span>
            </span>
          </label>
        ))}
        <div className={`mt-5 ${on ? "" : "opacity-50"}`}>
          <p className="mb-2 font-bold">Review level</p>
          {!on && <p className="mb-2 text-muted">Only used when review before publishing is on.</p>}
          {data.review_levels.map((level) => (
            <label key={level} className="mb-2 flex items-start gap-3">
              <input
                type="radio" name="level" disabled={!on} checked={form.review_level === level}
                onChange={() => set({ review_level: level })} className="mt-1.5 size-4 accent-brand"
              />
              <span>
                <span className="font-bold">
                  <span className="capitalize">{level}</span>
                  {defaults.review_level === level && <Default />}
                </span>
                <span className="block text-muted">{LEVELS[level]}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Rules that always hold a change</legend>
        <p className="mb-1 font-bold">Critical page types</p>
        <p className="mb-2 text-muted">A change to a page of a ticked type always waits for a second person.</p>
        <div className="mb-5 flex flex-wrap gap-x-6 gap-y-2">
          {data.page_types.map((type) => (
            <label key={type} className="flex items-center gap-2">
              <input
                type="checkbox" className="size-4 accent-brand" checked={form.critical_types.includes(type)}
                onChange={(e) => set({
                  critical_types: e.target.checked
                    ? [...form.critical_types, type]
                    : form.critical_types.filter((t) => t !== type),
                })}
              />
              <span>
                <span className="capitalize">{type}</span>
                {defaults.critical_types.includes(type) && <Default />}
              </span>
            </label>
          ))}
        </div>
        <label htmlFor="max" className="mb-1 block font-bold">
          Hold a change that touches more than this many pages
          <span className="font-normal text-muted"> (default: {defaults.max_pages_touched})</span>
        </label>
        <input
          id="max" type="number" min={1} max={100} value={form.max_pages_touched}
          onChange={(e) => set({ max_pages_touched: Math.max(1, Number(e.target.value) || 1) })}
          className="mb-5 w-28 rounded-md border border-rule bg-surface px-3 py-2"
        />
        <label htmlFor="words" className="mb-1 block font-bold">
          Watch words
          <span className="font-normal text-muted">
            {" "}(default: {defaults.watch_words.length ? defaults.watch_words.join(", ") : "none"})
          </span>
        </label>
        <p className="mb-1 text-muted">Separate with commas. A change that adds or removes one waits for a second person.</p>
        <input
          id="words" value={words} onChange={(e) => { setWords(e.target.value); setSaved(false); }}
          className="w-full rounded-md border border-rule bg-surface px-3 py-2"
        />
      </fieldset>

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Health check</legend>
        <p className="mb-2 font-bold">Quick health check</p>
        {([
          [true, "On", "Checks the changed pages, and the pages that link to them, right after every publish."],
          [false, "Off", "Nothing is checked after a publish. Problems wait for the next full health check."],
        ] as const).map(([value, label, meaning]) => (
          <label key={label} className="mb-2 flex items-start gap-3">
            <input
              type="radio" name="quick-lint" checked={form.quick_lint === value}
              onChange={() => set({ quick_lint: value })} className="mt-1.5 size-4 accent-brand"
            />
            <span>
              <span className="font-bold">
                {label}
                {defaults.quick_lint === value && <Default />}
              </span>
              <span className="block text-muted">{meaning}</span>
            </span>
          </label>
        ))}
        <p className="mb-2 mt-5 font-bold">How often the full health check runs</p>
        {data.lint_schedules.map((schedule) => (
          <label key={schedule} className="mb-2 flex items-start gap-3">
            <input
              type="radio" name="deep-lint" checked={form.deep_lint_schedule === schedule}
              onChange={() => set({ deep_lint_schedule: schedule })} className="mt-1.5 size-4 accent-brand"
            />
            <span>
              <span className="font-bold">
                <span className="capitalize">{schedule}</span>
                {defaults.deep_lint_schedule === schedule && <Default />}
              </span>
              <span className="block text-muted">{SCHEDULES[schedule]}</span>
            </span>
          </label>
        ))}
        <label htmlFor="stale" className="mb-1 mt-5 block font-bold">
          Flag a page not updated for this many days
          <span className="font-normal text-muted"> (default: {defaults.stale_after_days})</span>
        </label>
        <p className="mb-1 text-muted">Checked by the full health check. Set to 0 to switch this check off.</p>
        <input
          id="stale" type="number" min={0} max={3650} value={form.stale_after_days}
          onChange={(e) => set({ stale_after_days: Math.max(0, Math.round(Number(e.target.value) || 0)) })}
          className="w-28 rounded-md border border-rule bg-surface px-3 py-2"
        />
      </fieldset>

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Rubric prompt</legend>
        <label htmlFor="rubric" className="mb-1 block text-muted">
          Tells the AI what makes a change matter to this business unit.{" "}
          {form.rubric_prompt.trim() === defaults.rubric_prompt.trim()
            ? "(This is the default wording.)"
            : "(Changed from the default wording.)"}
        </label>
        <textarea
          id="rubric" rows={6} required value={form.rubric_prompt}
          onChange={(e) => set({ rubric_prompt: e.target.value })}
          className="w-full rounded-md border border-rule bg-surface px-3 py-2"
        />
      </fieldset>

      <Button>Save settings</Button>
    </form>
  );
}

const describe = (detail: Record<string, unknown>) =>
  Object.entries(detail)
    .map(([key, value]) => `${key}: ${typeof value === "string" ? value : JSON.stringify(value)}`)
    .join(", ");

export function AuditPage() {
  const { data, error } = useLoad(api.audit);
  if (!data) return <Loading error={error} />;

  return (
    <>
      <PageTitle>Audit trail</PageTitle>
      {data.entries.length === 0 && <Empty>Nothing has been recorded yet.</Empty>}
      <ul className="divide-y divide-rule">
        {data.entries.map((entry) => (
          <li key={entry.id} className="grid gap-x-6 py-3 sm:grid-cols-[11rem_1fr]">
            <span className="text-muted">{when(entry.at)} UTC</span>
            <span>
              <span className="font-bold">{entry.actor_name}</span>{" "}
              {entry.action.replaceAll("_", " ")}
              <span className="block break-words text-muted">{describe(entry.detail)}</span>
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}
