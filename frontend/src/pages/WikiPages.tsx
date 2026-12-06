import Markdown from "react-markdown";
import { api } from "../api";
import { useLoad } from "../auth";
import { Link, useRouter } from "../router";
import { Empty, Loading, marginClass, PageTitle, StatusWord, Tag } from "../components/ui";

const pageLink = (path: string) => `/wiki/page?path=${encodeURIComponent(path)}`;

export function WikiPage() {
  const { data, error } = useLoad(api.pages);
  if (!data) return <Loading error={error} />;
  const types = data.page_types.filter((type) => data.pages.some((p) => p.type === type));

  return (
    <>
      <PageTitle>Wiki</PageTitle>
      {data.pages.length === 0 && (
        <Empty>The wiki has no pages yet. They appear here as soon as a proposal is published.</Empty>
      )}
      {types.map((type) => (
        <section key={type} className="mb-8">
          <h2 className="mb-2 text-lg font-bold">{type[0].toUpperCase() + type.slice(1)} pages</h2>
          <ul className="space-y-2">
            {data.pages.filter((p) => p.type === type).map((page) => (
              <li key={page.path} className={`bg-surface py-2 pl-4 pr-3 ${marginClass(page.status)}`}>
                <div className="flex flex-wrap items-baseline gap-x-3">
                  <Link to={pageLink(page.path)} className="font-serif text-lg font-semibold text-brand-deep underline">
                    {page.title}
                  </Link>
                  <StatusWord status={page.status} />
                  {page.critical && <Tag>critical</Tag>}
                </div>
                <p className="text-muted">{page.description}</p>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

export function WikiReadPage() {
  const path = new URLSearchParams(useRouter().search).get("path") ?? "";
  const { data: page, error } = useLoad(() => api.page(path), [path]);
  if (!page) return <Loading error={error} />;

  return (
    <>
      <p className="mb-3">
        <Link to="/wiki" className="text-brand underline">Wiki</Link>
        <span className="text-muted"> / {page.type} pages</span>
      </p>
      <PageTitle>{page.title}</PageTitle>
      <p className="mb-6 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <StatusWord status={page.status} />
        {page.critical && <Tag>critical</Tag>}
        <span className="text-muted">
          {page.last_verified_at
            ? `Last verified ${page.last_verified_at.slice(0, 10)} by ${page.last_verified_by}.`
            : "No second person has checked this page yet."}{" "}
          Updated {page.updated}.
        </span>
      </p>
      <article className={`bg-surface py-5 pl-6 pr-5 ${marginClass(page.status)}`}>
        <div className="knowledge">
          <Markdown>{page.body}</Markdown>
        </div>
      </article>
      <h2 className="mb-1 mt-8 font-bold">Sources</h2>
      {page.sources.length ? (
        <ul className="text-muted">
          {page.sources.map((source) => <li key={source}>{source}</li>)}
        </ul>
      ) : (
        <p className="text-muted">None recorded.</p>
      )}
    </>
  );
}
