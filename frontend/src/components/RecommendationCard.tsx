import { ChevronRight, ExternalLink } from "lucide-react";
import Link from "next/link";
import { cn, Tag } from "@/components/ui";
import type { Affinity, Recommendation } from "@/lib/chat";
import { GROUP_TYPE_LABEL } from "@/lib/labels";
import { AffinityBreakdown, applicableAxes } from "./chat/AffinityRadar";
import { UniversityLogo } from "./UniversityLogo";

const AFFINITY_STYLE: Record<Affinity, string> = {
  alta: "bg-prussian-wash text-prussian-ink",
  media: "bg-paper-deep text-ink-muted",
  baja: "bg-paper-deep text-ink-subtle",
};

/**
 * Recomendación del asistente (SCRUM-142): tarjeta sobria con la universidad, por qué encaja,
 * las líneas que coinciden, el desglose de la afinidad y el enlace a la fuente oficial.
 */
export function RecommendationCard({
  rec: r,
  n,
  from,
  openBreakdown = false,
}: {
  rec: Recommendation;
  n?: number;
  from?: string;
  openBreakdown?: boolean;
}) {
  const href = `/grupos/${r.group_id}${from ? `?${new URLSearchParams({ volver: from })}` : ""}`;
  const typeLabel = GROUP_TYPE_LABEL[r.group_type] ?? r.group_type;
  const hasBreakdown = applicableAxes(r).length > 0;
  const headingId = `rec-${r.group_id}-${n ?? 0}`;

  return (
    <article
      aria-labelledby={headingId}
      className="rounded-[var(--radius-plate)] border border-rule bg-paper p-4 shadow-[var(--shadow-card)] transition-[border-color,box-shadow] duration-200 hover:border-rule-strong sm:p-5"
    >
      <div className="flex items-start gap-3">
        <UniversityLogo code={r.university_code} name={r.university_name} />
        <div className="min-w-0 flex-1">
          <h3 id={headingId} className="text-[0.9375rem] leading-snug font-semibold text-balance">
            {n !== undefined && <span className="tabular mr-1.5 text-ink-subtle">{n}.</span>}
            <Link href={href} className="hover:text-prussian hover:underline hover:underline-offset-4">
              {r.group_name}
            </Link>
            {r.acronym && <span className="ml-2 text-sm font-normal text-ink-subtle">{r.acronym}</span>}
          </h3>
          <p className="mt-0.5 text-sm text-ink-subtle">
            {r.university_name} · {r.city} · {typeLabel}
          </p>
        </div>
        <span
          title="Afinidad con tu consulta"
          className={cn("tabular shrink-0 rounded-full px-2.5 py-1 text-xs font-medium", AFFINITY_STYLE[r.affinity])}
        >
          {r.components ? `${Math.round(100 * r.score)} %` : `Afinidad ${r.affinity}`}
        </span>
      </div>

      <p className="mt-3 text-[0.9375rem] leading-relaxed text-ink">{r.explanation}</p>

      {r.tags.length > 0 && (
        <ul aria-label="Líneas que coinciden" className="mt-3 flex flex-wrap gap-1.5">
          {r.tags.map((t) => (
            <li key={t}>
              <Tag className="max-w-[18rem] truncate" title={t}>
                {t}
              </Tag>
            </li>
          ))}
        </ul>
      )}

      {hasBreakdown && (
        <details open={openBreakdown} className="group/d mt-4 rounded-lg bg-paper-deep px-3 py-2">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 text-sm text-ink-muted select-none hover:text-ink [&::-webkit-details-marker]:hidden">
            <ChevronRight aria-hidden className="size-4 transition-transform duration-200 group-open/d:rotate-90" />
            Por qué esta afinidad
          </summary>
          <div className="mt-3 pb-1">
            <AffinityBreakdown rec={r} />
          </div>
        </details>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-rule pt-3 text-sm">
        <Link href={href} className="inline-flex items-center gap-1 font-medium text-ink hover:text-prussian">
          Ver ficha del grupo
          <ChevronRight aria-hidden className="size-4" />
        </Link>
        <a
          href={r.official_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-ink-subtle hover:text-ink"
        >
          Fuente oficial
          <ExternalLink aria-hidden className="size-3.5" />
          <span className="sr-only"> (se abre en una pestaña nueva)</span>
        </a>
      </div>
    </article>
  );
}
