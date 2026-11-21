import Link from "next/link";
import type { Affinity, Recommendation } from "@/lib/chat";
import { COMPONENT_COLOR, COMPONENT_LABEL, GROUP_TYPE_LABEL } from "@/lib/labels";

const AFFINITY_STYLE: Record<Affinity, string> = {
  alta: "bg-green-50 text-green-800 border-green-200",
  media: "bg-amber-50 text-amber-800 border-amber-200",
  baja: "bg-surface text-muted border-line",
};

/** Tarjeta de recomendación del asistente (SCRUM-63). */
export function RecommendationCard({ rec: r, from }: { rec: Recommendation; from?: string }) {
  const href = `/grupos/${r.group_id}${from ? `?${new URLSearchParams({ volver: from })}` : ""}`;
  return (
    <article className="rounded-xl border border-line bg-white p-4 transition-shadow hover:shadow-md">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-full bg-brand-soft px-2 py-0.5 font-medium text-brand-strong">
          {r.university_code}
        </span>
        <span className="rounded-full bg-surface px-2 py-0.5 text-muted">
          {GROUP_TYPE_LABEL[r.group_type] ?? r.group_type}
        </span>
        <span
          className={`ml-auto rounded-full border px-2 py-0.5 font-medium ${AFFINITY_STYLE[r.affinity]}`}
          title="Nivel de afinidad con tu consulta"
        >
          Afinidad {r.affinity}
          {r.components && ` · ${Math.round(100 * r.score)} %`}
        </span>
      </div>
      <h3 className="mt-2 font-semibold leading-snug text-ink">
        <Link href={href} className="hover:text-brand hover:underline">
          {r.group_name}
          {r.acronym && <span className="font-normal text-subtle"> ({r.acronym})</span>}
        </Link>
      </h3>
      <p className="text-sm text-muted">
        {r.university_name} · {r.city}
      </p>
      <p className="mt-2 text-sm text-ink">{r.explanation}</p>
      {r.tags.length > 0 && (
        <ul aria-label="Temas" className="mt-2 flex flex-wrap gap-1.5">
          {r.tags.map((t) => (
            <li key={t} className="rounded-md border border-line bg-surface px-2 py-0.5 text-xs text-ink">
              {t}
            </li>
          ))}
        </ul>
      )}
      {r.contributions && Object.keys(r.contributions).length > 0 && <ScoreBreakdown rec={r} />}
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm font-medium">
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

/** Desglose del score por variable del ranking (SCRUM-47): barra apilada y valores al desplegar. */
function ScoreBreakdown({ rec: r }: { rec: Recommendation }) {
  const parts = Object.entries(r.contributions ?? {}).filter(([, v]) => (v ?? 0) > 0) as [string, number][];
  if (parts.length === 0) return null;
  return (
    <details className="mt-3 text-xs text-muted">
      <summary className="cursor-pointer select-none">
        <span className="sr-only">Desglose de la afinidad</span>
        <span
          aria-hidden
          className="ml-1 inline-flex h-2 w-40 max-w-[60%] gap-0.5 overflow-hidden rounded-full align-middle"
        >
          {parts.map(([k, v]) => (
            <span key={k} style={{ width: `${100 * v}%`, background: COMPONENT_COLOR[k] }} />
          ))}
          <span className="flex-1 bg-line" />
        </span>
        <span className="ml-2">¿Por qué esta afinidad?</span>
      </summary>
      <ul className="mt-2 space-y-1">
        {parts.map(([k, v]) => (
          <li key={k} className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-sm" style={{ background: COMPONENT_COLOR[k] }} />
            <span className="flex-1">{COMPONENT_LABEL[k] ?? k}</span>
            <span className="tabular-nums text-ink">
              {Math.round(100 * (r.components?.[k as keyof typeof r.components] ?? 0))} % · aporta {Math.round(100 * v)}{" "}
              pts
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}
