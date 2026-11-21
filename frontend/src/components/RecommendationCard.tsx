import Link from "next/link";
import { catalogCode, HerbariumLabel, Specimen, Tag } from "@/components/ui";
import type { Affinity, Recommendation } from "@/lib/chat";
import { GROUP_TYPE_LABEL } from "@/lib/labels";
import { AffinityBreakdown, applicableAxes } from "./chat/AffinityRadar";

const AFFINITY_TONE: Record<Affinity, "chlorophyll" | "outline" | "ink"> = {
  alta: "chlorophyll",
  media: "outline",
  baja: "outline",
};

/**
 * Recomendación del asistente como espécimen del herbario (SCRUM-63 → SCRUM-116): lámina con la ilustración
 * del grupo, su etiqueta de herbario (fuente oficial) y el desglose de la afinidad por variable.
 * La ilustración usa lo que trae la recomendación: hojas = líneas que coinciden con la consulta; en flor si
 * la variable de actividad investigadora es > 0.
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
  const leaves = Math.max(r.matched_lines.length, r.tags.length, 1);
  const activity = r.components?.activity;
  const active = activity == null ? undefined : activity > 0;
  const hasBreakdown = applicableAxes(r).length > 0;
  const headingId = `rec-${r.group_id}-${n ?? 0}`;

  return (
    <article
      aria-labelledby={headingId}
      className="group/plate relative grid gap-0 rounded-[var(--radius-plate)] border border-rule bg-paper-deep transition-colors duration-200 hover:border-ink focus-within:border-ink md:grid-cols-[13rem_1fr]"
    >
      {/* Lámina: espécimen y etiqueta */}
      <div className="relative border-b border-rule bg-paper p-4 md:border-r md:border-b-0">
        <p className="folio flex justify-between text-ink-subtle">
          <span>Fig. {n ?? "—"}</span>
          <span className="tabular">{r.university_code}</span>
        </p>
        <Specimen
          data={{ id: r.group_id, lines: leaves, researchers: 4, publications: 0, active }}
          className="mx-auto max-h-56 w-auto max-w-[10rem]"
          title={`Lámina ilustrada de ${r.group_name}: ${leaves} ${
            leaves === 1 ? "línea coincide" : "líneas coinciden"
          } con tu consulta (hojas)${active === undefined ? "" : active ? ", con actividad reciente (en flor)" : ", sin actividad reciente (en reposo)"}.`}
        />
      </div>

      <div className="min-w-0 p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Tag tone={AFFINITY_TONE[r.affinity]} title="Nivel de afinidad con tu consulta">
            Afinidad {r.affinity}
            {r.components && <span className="tabular"> · {Math.round(100 * r.score)} %</span>}
          </Tag>
          <Tag>{typeLabel}</Tag>
        </div>

        <h3 id={headingId} className="mt-3 font-display text-2xl leading-tight font-light text-balance italic [font-variation-settings:'opsz'_48]">
          <Link
            href={href}
            className="decoration-chlorophyll decoration-1 underline-offset-4 transition-colors duration-200 hover:text-chlorophyll hover:underline"
          >
            {r.group_name}
          </Link>
          {r.acronym && <span className="ml-2 font-mono text-sm not-italic text-ink-subtle">{r.acronym}</span>}
        </h3>
        <p className="mt-1 text-sm text-ink-muted">
          {r.university_name} · {r.city}
        </p>

        <p className="mt-4 max-w-[60ch] text-[0.9375rem] leading-relaxed text-ink">
          <span className="folio mr-2 text-ink-subtle">Nota</span>
          {r.explanation}
        </p>

        {r.tags.length > 0 && (
          <ul aria-label="Líneas que coinciden" className="mt-3 flex flex-wrap gap-1.5">
            {r.tags.map((t) => (
              <li key={t}>
                <Tag className="max-w-[18rem] truncate normal-case tracking-normal" title={t}>
                  {t}
                </Tag>
              </li>
            ))}
          </ul>
        )}

        {hasBreakdown && (
          <details open={openBreakdown} className="group/d mt-5 border-t border-rule pt-3">
            <summary className="folio flex cursor-pointer list-none items-center gap-2 text-ink-muted select-none hover:text-ink [&::-webkit-details-marker]:hidden">
              <svg aria-hidden viewBox="0 0 12 12" className="size-3 transition-transform duration-200 group-open/d:rotate-90" fill="none" stroke="currentColor" strokeWidth="1.25">
                <path d="M4 2l4 4-4 4" />
              </svg>
              ¿Por qué esta afinidad?
            </summary>
            <div className="mt-4">
              <AffinityBreakdown rec={r} />
            </div>
          </details>
        )}

        <div className="mt-5 flex flex-wrap items-end justify-between gap-4">
          <Link
            href={href}
            className="group/btn relative inline-flex items-center gap-3 text-[0.9375rem] font-medium text-ink after:absolute after:inset-x-0 after:-bottom-0.5 after:h-px after:bg-current"
          >
            Abrir la ficha
            <svg aria-hidden viewBox="0 0 24 12" className="h-3 w-6 transition-transform duration-300 group-hover/btn:translate-x-1" fill="none" stroke="currentColor" strokeWidth="1.25">
              <path d="M0 6h22M17 1l5 5-5 5" />
            </svg>
          </Link>
          <HerbariumLabel
            className="w-full max-w-[17rem] p-3 text-sm sm:w-auto"
            code={catalogCode(r.university_code, r.tags[0] ?? typeLabel, r.group_id)}
            name={r.acronym ?? r.group_name}
            university={r.university_code}
            area={r.tags[0]}
            sourceUrl={r.official_url}
            sourceLabel="Ficha oficial"
          />
        </div>
      </div>
    </article>
  );
}
