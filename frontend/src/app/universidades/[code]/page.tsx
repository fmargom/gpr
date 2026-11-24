import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { ButtonLink, Plate, Section, Stat, StatRow, Tag } from "@/components/ui";
import { SpecimenGrid } from "@/components/dashboard/Bouquet";
import { UniversityLogo } from "@/components/UniversityLogo";
import { CoverageLedger, EmptyNote, LedgerBars, SdgSpectrum, YearRings } from "@/components/dashboard/charts";
import { KPI_FIELDS, isPending } from "@/components/dashboard/KpiLedger";
import {
  fetchGroupSpecimens,
  fetchOpportunities,
  fetchUniversities,
  fetchUniversityStats,
  fetchUniversityUnits,
} from "@/components/dashboard/data";
import { GROUP_TYPE_LABEL, UNIT_TYPE_LABEL, UNIVERSITIES } from "@/lib/labels";
import type { GroupType, OpportunityType, OrgUnit } from "@/types/domain";

// SCRUM-119 / SCRUM-143: ficha de una universidad.
export const dynamic = "force-dynamic";

type Props = { params: Promise<{ code: string }> };

const OPP_TYPE: Record<OpportunityType, string> = {
  phd: "Doctorado",
  postdoc: "Postdoc",
  contract: "Contrato",
  grant: "Ayuda",
  internship: "Prácticas",
  scholarship: "Beca",
  tfg: "TFG",
  tfm: "TFM",
  hosting_offer: "Grupo de acogida",
  other: "Otra",
};

const dateFmt = new Intl.DateTimeFormat("es-ES", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "Europe/Madrid",
});

const load = cache(async (raw: string) => {
  const code = raw.toUpperCase();
  if (!/^[A-Z0-9]{2,12}$/.test(code)) return null;
  const [list, stats] = await Promise.all([fetchUniversities(), fetchUniversityStats(code)]);
  const summary = list?.find((u) => u.code.toUpperCase() === code);
  const known = UNIVERSITIES.find((u) => u.code === code);
  // 404 solo si la API respondió y no la conoce (y tampoco es una universidad del MVP).
  if (!summary && !stats && !known && list !== null) return null;
  return {
    code,
    summary,
    stats,
    name: summary?.name ?? stats?.name ?? known?.name ?? code,
    city: summary?.city ?? known?.city ?? null,
  };
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const data = await load((await params).code);
  return data
    ? { title: data.name, description: `Investigación en ${data.name}: grupos, áreas, ODS y oportunidades.` }
    : { title: "Universidad no encontrada" };
}

export default async function UniversityPage({ params }: Props) {
  const data = await load((await params).code);
  if (!data) notFound();
  const { code, summary, stats, name, city } = data;

  const [groups, opportunities, units] = await Promise.all([
    fetchGroupSpecimens(code, 8),
    fetchOpportunities(code, 12),
    fetchUniversityUnits(code),
  ]);
  // Primero las que convoca la propia universidad; después las de otras entidades ligadas a sus grupos.
  const ownOpp = (org: string | null) => !!org && fold(org).includes(fold(name));
  const opps = [...opportunities]
    .sort((a, b) => Number(ownOpp(b.organization)) - Number(ownOpp(a.organization)))
    .slice(0, 6);
  const unitTree = buildUnitTree(units);
  const nUnits = unitTree.reduce((n, u) => n + 1 + u.children.length, 0);
  // Numeración de secciones: la de unidades solo aparece si hay unidades cargadas (SCRUM-136).
  let sec = 3;
  const nextSec = () => ++sec;
  const latest = groups.reduce<string | null>((m, g) => (!m || g.retrievedAt > m ? g.retrievedAt : m), null);
  const pendingKpis = KPI_FIELDS.filter(({ key }) => isPending(key, stats?.kpis[key]));

  return (
    <article className="mx-auto max-w-6xl px-4 pt-8 pb-10 sm:px-8 sm:pt-10">
      <nav aria-label="Migas" className="text-sm text-ink-subtle">
        <Link href="/universidades" className="hover:text-ink">
          Universidades
        </Link>
        <span aria-hidden> / </span>
        <span aria-current="page" className="text-ink">
          {code}
        </span>
      </nav>

      <header className="mt-6 border-b border-rule pb-10">
        <div className="flex items-start gap-4">
          <UniversityLogo code={code} name={name} size="lg" />
          <div className="min-w-0">
            <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">{name}</h1>
            <p className="mt-1 text-[0.9375rem] text-ink-subtle">
              {[city, summary?.region].filter(Boolean).join(" · ")}
            </p>
          </div>
        </div>
        <div>
          <p className="mt-6 max-w-[65ch] text-[0.9375rem] leading-relaxed text-ink-muted">
            {stats ? (
              <>
                Incluye{" "}
                <strong className="font-medium text-ink">{stats.kpis.groups.toLocaleString("es-ES")} grupos</strong>{" "}
                activos con {stats.kpis.lines.toLocaleString("es-ES")} líneas de investigación
                {stats.top_areas[0] ? (
                  <>
                    ; el área con más grupos es{" "}
                    <strong className="font-medium text-ink">{stats.top_areas[0].label}</strong>.
                  </>
                ) : (
                  "."
                )}
              </>
            ) : (
              "Las cifras de esta universidad no están disponibles ahora mismo. Los grupos y sus fuentes siguen accesibles."
            )}
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <ButtonLink href={`/explorar?university=${encodeURIComponent(code)}`} arrow>
              Ver sus grupos
            </ButtonLink>
            <ButtonLink href={`/comparar?u=${encodeURIComponent(code)}`} variant="ink">
              Comparar con otra universidad
            </ButtonLink>
            {summary?.website && (
              <a
                href={summary.website}
                target="_blank"
                rel="noopener"
                className="ml-2 text-sm text-prussian hover:underline"
              >
                Web oficial ↗
              </a>
            )}
          </div>
        </div>
      </header>

      <Section number={1} kicker="Cifras" title="Cifras clave" id="cifras">
        <StatRow className="sm:grid-cols-3 lg:grid-cols-5">
          {KPI_FIELDS.map(({ key, label }) => {
            const v = stats?.kpis[key];
            return (
              <Stat
                key={key}
                label={label}
                value={isPending(key, v) ? "—" : v!}
                note={isPending(key, v) ? "Aún no cargado" : undefined}
              />
            );
          })}
        </StatRow>
        {pendingKpis.length > 0 && stats && (
          <p className="mt-6 max-w-[60ch] text-sm text-ink-muted">
            «—» en {pendingKpis.map((k) => k.label.toLowerCase()).join(" y ")}: dato aún no disponible para esta
            universidad (no significa cero).
          </p>
        )}
        {stats?.coverage && (
          <div className="mt-14 grid gap-12 xl:grid-cols-2 xl:gap-10">
            <CoverageLedger kpis={stats.kpis} coverage={stats.coverage} />
            {stats.publications_by_year?.length ? (
              <YearRings items={stats.publications_by_year} caption="Publicaciones de sus grupos por año · OpenAlex" />
            ) : (
              <EmptyNote>Todavía no hay publicaciones de OpenAlex enlazadas a grupos de esta universidad.</EmptyNote>
            )}
          </div>
        )}
        {stats?.notes && stats.notes.length > 0 && (
          <aside
            aria-label="Limitaciones de los datos"
            className="mt-8 max-w-[70ch] rounded-xl border border-rule bg-paper-deep p-4"
          >
            <p className="text-sm font-medium text-ink">Sobre estos datos</p>
            <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-ink-muted">
              {stats.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </aside>
        )}
      </Section>

      <Section
        number={2}
        kicker="Distribución"
        title="Áreas y ODS"
        id="areas"
        intro="Grupos por área de conocimiento y líneas de investigación por Objetivo de Desarrollo Sostenible."
      >
        <div className="grid gap-14 xl:grid-cols-2 xl:gap-10">
          {stats?.top_areas.length ? (
            <LedgerBars items={stats.top_areas} caption="Grupos por área" unit={["grupo", "grupos"]} />
          ) : (
            <EmptyNote>Sin áreas registradas todavía.</EmptyNote>
          )}
          {stats?.sdg.length ? (
            <SdgSpectrum items={stats.sdg} />
          ) : (
            <EmptyNote>Las líneas aún no tienen ODS asignados.</EmptyNote>
          )}
        </div>
      </Section>

      <Section number={3} kicker="Tipos de entidad" title="Cómo se organiza" id="tipos">
        {stats?.group_types.length ? (
          <LedgerBars
            items={stats.group_types}
            caption="Unidades por tipo"
            unit={["unidad", "unidades"]}
            tone="ochre"
            formatLabel={(l) => GROUP_TYPE_LABEL[l as GroupType] ?? l}
          />
        ) : (
          <EmptyNote>Sin datos de tipos de entidad.</EmptyNote>
        )}
      </Section>

      {unitTree.length > 0 && (
        <Section
          number={nextSec()}
          kicker="Unidades"
          title="Facultades, escuelas y departamentos"
          id="unidades"
          intro={`${nUnits.toLocaleString("es-ES")} unidades organizativas con grupos catalogados, agrupadas por la unidad de la que dependen.`}
        >
          <ul className="columns-1 gap-x-10 md:columns-2 xl:columns-3">
            {unitTree.map((u) => (
              <li key={u.id} className="mb-6 break-inside-avoid">
                <UnitRow unit={u} strong />
                {u.children.length > 0 && (
                  <ul className="mt-1 border-l border-rule pl-4">
                    {u.children.map((c) => (
                      <li key={c.id}>
                        <UnitRow unit={c} />
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section
        number={nextSec()}
        kicker="Grupos"
        title="Grupos con más actividad"
        id="grupos"
        intro="Ordenados por número de líneas e investigadores."
      >
        {groups.length ? (
          <SpecimenGrid groups={groups} />
        ) : (
          <EmptyNote>No hemos podido cargar los grupos ahora mismo.</EmptyNote>
        )}
        <p className="mt-6">
          <ButtonLink href={`/explorar?university=${encodeURIComponent(code)}`} variant="quiet">
            Explorar todos los grupos de {code}
          </ButtonLink>
        </p>
      </Section>

      <Section number={nextSec()} kicker="Oportunidades" title="Convocatorias abiertas" id="oportunidades"
        intro={`Becas, contratos y plazas que convoca la ${name} o que convocan otras entidades y encajan con sus grupos. Plazos vencidos excluidos.`}>
        {opps.length ? (
          <ul className="grid gap-6 md:grid-cols-2">
            {opps.map((o) => (
              <li key={o.id}>
                <Plate
                  interactive
                  folio={
                    <span className="flex justify-between gap-3">
                      <span>{OPP_TYPE[o.type] ?? o.type}</span>
                      {o.status === "upcoming" && <span>Próxima</span>}
                    </span>
                  }
                  className="h-full"
                >
                  <h3 className="leading-snug font-medium">
                    <a
                      href={o.url}
                      target="_blank"
                      rel="noopener"
                      className="after:absolute after:inset-0 hover:text-prussian"
                    >
                      {o.title}
                    </a>
                  </h3>
                  {o.organization && (
                    <p className="mt-2 text-sm text-ink-muted">
                      {ownOpp(o.organization) ? "Convoca esta universidad" : `Convoca otra entidad: ${o.organization}`}
                    </p>
                  )}
                  <p className="tabular mt-3 text-sm text-ink-subtle">
                    {o.deadline ? `Plazo: ${dateFmt.format(new Date(o.deadline))}` : "Plazo sin fecha"}
                  </p>
                </Plate>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyNote>No hay oportunidades abiertas vinculadas a esta universidad en este momento.</EmptyNote>
        )}
      </Section>

      <Section number={nextSec()} kicker="Procedencia" title="Fuentes y actualización" id="fuentes">
        <dl className="grid max-w-3xl gap-x-6 gap-y-4 sm:grid-cols-[12rem_1fr]">
          <dt className="text-sm text-ink-subtle">Última actualización</dt>
          <dd className="tabular text-sm">{latest ? dateFmt.format(new Date(latest)) : "—"}</dd>
          <dt className="text-sm text-ink-subtle">Grupos e investigadores</dt>
          <dd className="text-sm text-ink-muted">
            Portales oficiales de investigación de la universidad; cada ficha de grupo enlaza su fuente.
          </dd>
          {summary?.website && (
            <>
              <dt className="text-sm text-ink-subtle">Web institucional</dt>
              <dd className="text-sm">
                <a
                  href={summary.website}
                  target="_blank"
                  rel="noopener"
                  className="underline decoration-rule underline-offset-2 hover:decoration-ink"
                >
                  {summary.website.replace(/^https?:\/\//, "").replace(/\/$/, "")}
                </a>
              </dd>
            </>
          )}
          {summary?.ror_id && (
            <>
              <dt className="text-sm text-ink-subtle">ROR</dt>
              <dd className="tabular font-mono text-sm">
                <a
                  href={summary.ror_id.startsWith("http") ? summary.ror_id : `https://ror.org/${summary.ror_id}`}
                  target="_blank"
                  rel="noopener"
                  className="underline decoration-rule underline-offset-2 hover:decoration-ink"
                >
                  {summary.ror_id.replace(/^https?:\/\/ror\.org\//, "")}
                </a>
              </dd>
            </>
          )}
          <dt className="text-sm text-ink-subtle">Método</dt>
          <dd className="text-sm text-ink-muted">
            Solo grupos activos y no duplicados. Son recuentos de volumen, no indicadores de calidad.{" "}
            {!stats && (
              <Tag tone="oxide" className="ml-1">
                Cifras no disponibles
              </Tag>
            )}
          </dd>
        </dl>
      </Section>
    </article>
  );
}

type UnitNode = OrgUnit & { children: OrgUnit[] };

/**
 * SCRUM-136: unidades con grupos agrupadas por su unidad padre (un nivel). Se omiten las unidades sin grupos que
 * tampoco tienen hijas con grupos.
 */
function buildUnitTree(units: OrgUnit[]): UnitNode[] {
  const byId = new Map(units.map((u) => [u.id, u]));
  const roots = new Map<number, UnitNode>();
  const rootOf = (u: OrgUnit) => {
    const p = u.parent_unit_id != null ? byId.get(u.parent_unit_id) : undefined;
    return p && p.id !== u.id ? p : null;
  };
  for (const u of units) {
    const p = rootOf(u);
    if (!p) {
      if (!roots.has(u.id)) roots.set(u.id, { ...u, children: [] });
    } else if (u.groups > 0) {
      if (!roots.has(p.id)) roots.set(p.id, { ...p, children: [] });
      roots.get(p.id)!.children.push(u);
    }
  }
  const byName = (a: OrgUnit, b: OrgUnit) => b.groups - a.groups || a.name.localeCompare(b.name, "es");
  return [...roots.values()]
    .filter((r) => r.groups > 0 || r.children.length > 0)
    .map((r) => ({ ...r, children: r.children.sort(byName) }))
    .sort((a, b) => b.children.length - a.children.length || byName(a, b));
}

function UnitRow({ unit, strong }: { unit: OrgUnit; strong?: boolean }) {
  return (
    <div className="flex items-baseline gap-2 border-b border-rule py-1.5">
      <span className="min-w-0 flex-1">
        <span className="mr-2 text-xs text-ink-subtle">{UNIT_TYPE_LABEL[unit.type] ?? "Unidad"}</span>
        <span className={strong ? "font-medium text-ink" : "text-sm text-ink"}>{unit.name}</span>
      </span>
      <span className="tabular shrink-0 text-xs text-ink-subtle">
        {unit.groups > 0 ? `${unit.groups.toLocaleString("es-ES")} ${unit.groups === 1 ? "grupo" : "grupos"}` : "—"}
      </span>
    </div>
  );
}

/** Minúsculas y sin tildes, para comparar el nombre de la universidad con la entidad convocante. */
function fold(s: string): string {
  return s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}
