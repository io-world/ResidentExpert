import { useEffect, useState, type FormEvent } from "react";
import { api, type ReviewLevel, type Settings } from "../api";
import { useLoad } from "../auth";
import { Button, Empty, Loading, Notice, PageTitle, when } from "../components/ui";

const LEVELS: Record<ReviewLevel, string> = {
  cautious: "Every change waits for a second person.",
  balanced: "Changes rated Medium or High wait. Low goes live as unverified.",
  flexible: "Only changes rated High wait. The rest go live as unverified.",
};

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
        <label className="flex items-start gap-3">
          <input
            type="checkbox" checked={on} className="mt-1.5 size-4 accent-brand"
            onChange={(e) => set({ review_before_publishing: e.target.checked })}
          />
          <span>
            <span className="font-bold">Review before publishing</span>
            <span className="block text-muted">
              {on
                ? "Changes that matter wait for a second person."
                : "Off: nothing waits. Every change goes live as unverified. Rules and ratings are still recorded."}
            </span>
          </span>
        </label>
        <div className={`mt-5 ${on ? "" : "opacity-50"}`}>
          <p className="mb-2 font-bold">Review level</p>
          {data.review_levels.map((level) => (
            <label key={level} className="mb-2 flex items-start gap-3">
              <input
                type="radio" name="level" disabled={!on} checked={form.review_level === level}
                onChange={() => set({ review_level: level })} className="mt-1.5 size-4 accent-brand"
              />
              <span>
                <span className="font-bold capitalize">{level}</span>
                <span className="block text-muted">{LEVELS[level]}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Rules that always hold a change</legend>
        <p className="mb-2 font-bold">Critical page types</p>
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
              <span className="capitalize">{type}</span>
            </label>
          ))}
        </div>
        <label htmlFor="max" className="mb-1 block font-bold">Hold a change that touches more than this many pages</label>
        <input
          id="max" type="number" min={1} max={100} value={form.max_pages_touched}
          onChange={(e) => set({ max_pages_touched: Math.max(1, Number(e.target.value) || 1) })}
          className="mb-5 w-28 rounded-md border border-rule bg-surface px-3 py-2"
        />
        <label htmlFor="words" className="mb-1 block font-bold">Watch words</label>
        <p className="mb-1 text-muted">Separate with commas. A change that adds or removes one is held.</p>
        <input
          id="words" value={words} onChange={(e) => { setWords(e.target.value); setSaved(false); }}
          className="w-full rounded-md border border-rule bg-surface px-3 py-2"
        />
      </fieldset>

      <fieldset className="mb-8 border-t border-rule pt-5">
        <legend className="pr-3 text-lg font-bold">Rubric prompt</legend>
        <label htmlFor="rubric" className="mb-1 block text-muted">
          Tells the AI what makes a change matter to this business unit.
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
