import Link from "next/link";
import type { SearchResult } from "@/lib/api";
import { GROUP_TYPE_LABEL, MATCHED_FIELD_LABEL } from "@/lib/labels";

export function ResultCard({ result: r, from }: { result: SearchResult; from?: string }) {
  const href = `/grupos/${r.group_id}${from ? `?${new URLSearchParams({ volver: from })}` : ""}`;
  const evidence = r.matched_fields.map((f) => MATCHED_FIELD_LABEL[f] ?? f);
  return (
    <article className="rounded-xl border border-line p-5 transition-shadow hover:shadow-md">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-full bg-brand-soft px-2 py-0.5 font-medium text-brand-strong">
          {r.university_code}
        </span>
        <span className="rounded-full bg-surface px-2 py-0.5 text-muted">
          {GROUP_TYPE_LABEL[r.group_type] ?? r.group_type}
        </span>
        <span className="text-subtle">{r.city}</span>
      </div>
      <h2 className="mt-2 text-lg font-semibold leading-snug text-ink">
        <Link href={href} className="hover:text-brand hover:underline">
          {r.group_name}
          {r.acronym && <span className="font-normal text-subtle"> ({r.acronym})</span>}
        </Link>
      </h2>
      <p className="text-sm text-muted">{r.university_name}</p>

      {r.matched_lines.length > 0 && (
        <div className="mt-3">
          <p className="text-xs font-medium uppercase tracking-wide text-subtle">Líneas que encajan</p>
          <ul className="mt-1 flex flex-wrap gap-1.5">
            {r.matched_lines.map((l) => (
              <li key={l.line_id} className="rounded-md border border-line bg-surface px-2 py-1 text-sm text-ink">
                {l.name}
              </li>
            ))}
          </ul>
        </div>
      )}
      {evidence.length > 0 && <p className="mt-3 text-xs text-subtle">Coincide en: {evidence.join(", ")}</p>}

      <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-sm font-medium">
        <Link href={href} className="text-brand hover:underline">
          Ver detalle →
        </Link>
        <a
          href={r.official_url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-muted hover:text-ink hover:underline"
        >
          Fuente oficial ↗
        </a>
      </div>
    </article>
  );
}
