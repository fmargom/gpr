import type { Metadata } from "next";
import Link from "next/link";
import { Tag } from "@/components/ui";
import { KpiLedger } from "@/components/dashboard/KpiLedger";
import { fetchUniversities, fetchUniversityStats } from "@/components/dashboard/data";
import { UniversityLogo } from "@/components/UniversityLogo";
import { UNIVERSITIES } from "@/lib/labels";
import type { UniversitySummary } from "@/types/domain";

// SCRUM-119 / SCRUM-143: universidades incluidas, con foto, logo y cifras. Datos de /universities + /stats.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Universidades",
  description: "Universidades incluidas en InvestigaES: grupos, líneas, investigadores, publicaciones y proyectos.",
};

export default async function UniversitiesPage() {
  const fromApi = await fetchUniversities();
  const universities: Pick<UniversitySummary, "code" | "name" | "city" | "image_credit">[] =
    fromApi && fromApi.length > 0
      ? fromApi
      : UNIVERSITIES.map((u) => ({ code: u.code, name: u.name, city: u.city, image_credit: null }));

  const details = await Promise.all(universities.map(async (u) => ({ u, stats: await fetchUniversityStats(u.code) })));
  const apiDown = fromApi === null;

  return (
    <div className="mx-auto max-w-6xl px-4 pt-10 pb-16 sm:px-8 sm:pt-14">
      <header className="max-w-3xl">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Universidades</h1>
        <p className="mt-3 text-[0.9375rem] leading-relaxed text-ink-muted">
          Las {universities.length} universidades cuyos grupos de investigación puedes consultar. Las cifras salen de
          sus portales oficiales de investigación y de OpenAlex (publicaciones).
        </p>
        {apiDown && (
          <p className="mt-4 flex flex-wrap items-center gap-3">
            <Tag tone="oxide">Cifras no disponibles ahora mismo</Tag>
            <span className="text-sm text-ink-muted">El servicio de datos está despertando; recarga en un minuto.</span>
          </p>
        )}
      </header>

      <ol className="mt-10 grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        {details.map(({ u, stats }) => {
          const noMembers = stats?.coverage && stats.kpis.researchers === 0;
          const noPubs = stats?.coverage && stats.kpis.researchers > 0 && stats.coverage.groups_with_publications === 0;
          return (
            <li key={u.code}>
              <article className="group relative flex h-full flex-col rounded-[var(--radius-plate)] border border-rule bg-paper p-5 shadow-[var(--shadow-card)] transition-[border-color,box-shadow] hover:border-rule-strong hover:shadow-[var(--shadow-pop)]">
                <div className="flex flex-1 flex-col">
                  <div className="flex items-center gap-4">
                    <UniversityLogo code={u.code} name={u.name} size="lg" />
                    <div className="min-w-0">
                      <h2 className="leading-snug font-semibold text-balance">
                        <Link href={`/universidades/${u.code.toLowerCase()}`} className="after:absolute after:inset-0 hover:text-prussian">
                          {u.name}
                        </Link>
                      </h2>
                      <p className="text-sm text-ink-subtle">{u.city}</p>
                    </div>
                  </div>
                  <KpiLedger kpis={stats?.kpis} className="mt-4 border-t border-rule pt-3" />
                  {(noMembers || noPubs) && (
                    <p className="mt-3">
                      <Tag tone="oxide">{noMembers ? "Sin investigadores publicados" : "Sin publicaciones enlazadas aún"}</Tag>
                    </p>
                  )}
                </div>
              </article>
            </li>
          );
        })}
      </ol>

      <p className="mt-10 max-w-[75ch] text-sm leading-relaxed text-ink-subtle">
        «—» = dato no disponible en la fuente o aún no enlazado. Recuentos de grupos activos y sin duplicados. Las
        publicaciones de OpenAlex se enlazan a cada grupo a través de sus investigadores (por ORCID o por nombre).
        Logotipos con licencia libre: ver <Link href="/creditos" className="underline underline-offset-2 hover:text-ink">créditos</Link>.
      </p>
    </div>
  );
}
