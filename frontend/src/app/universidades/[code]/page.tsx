import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { ButtonLink, Plate, Section, Stat, StatRow, Tag } from "@/components/ui";
import { SpecimenGrid } from "@/components/dashboard/Bouquet";
import { CampusPlate } from "@/components/dashboard/CampusPlate";
import { EmptyNote, LedgerBars, SdgSpectrum } from "@/components/dashboard/charts";
import { KPI_FIELDS, isPending } from "@/components/dashboard/KpiLedger";
import {
  fetchGroupSpecimens,
  fetchOpportunities,
  fetchUniversities,
  fetchUniversityStats,
} from "@/components/dashboard/data";
import { universityImage } from "@/lib/images";
import { GROUP_TYPE_LABEL, UNIVERSITIES } from "@/lib/labels";
import type { GroupType, OpportunityType } from "@/types/domain";

// SCRUM-119: herbario (detalle) de una universidad.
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

const dateFmt = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Madrid" });

const load = cache(async (raw: string) => {
  const code = raw.toUpperCase();
  if (!/^[A-Z0-9]{2,12}$/.test(code)) return null;
  const [list, stats] = await Promise.all([fetchUniversities(), fetchUniversityStats(code)]);
  const summary = list?.find((u) => u.code.toUpperCase() === code);
  const known = UNIVERSITIES.find((u) => u.code === code);
  // 404 solo si la API respondió y no la conoce (y tampoco es una universidad del MVP).
  if (!summary && !stats && !known && list !== null) return null;
  return { code, summary, stats, name: summary?.name ?? stats?.name ?? known?.name ?? code, city: summary?.city ?? known?.city ?? null };
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const data = await load((await params).code);
  return data
    ? { title: data.name, description: `Herbario de investigación de ${data.name}: grupos, áreas, ODS y oportunidades.` }
    : { title: "Universidad no encontrada" };
}

export default async function UniversityPage({ params }: Props) {
  const data = await load((await params).code);
  if (!data) notFound();
  const { code, summary, stats, name, city } = data;

  const [groups, opportunities] = await Promise.all([fetchGroupSpecimens(code, 8), fetchOpportunities(code, 6)]);
  const img = universityImage(code);
  const latest = groups.reduce<string | null>((m, g) => (!m || g.retrievedAt > m ? g.retrievedAt : m), null);
  const pendingKpis = KPI_FIELDS.filter(({ key }) => isPending(key, stats?.kpis[key]));

  return (
    <article className="mx-auto max-w-[88rem] px-4 pt-8 pb-10 sm:px-8 sm:pt-12">
      <nav aria-label="Migas" className="folio">
        <Link href="/universidades" className="hover:text-ink">
          Universidades
        </Link>
        <span aria-hidden> / </span>
        <span aria-current="page" className="text-ink">
          {code}
        </span>
      </nav>

      {/* Cabecera editorial */}
      <header className="mt-8 grid gap-10 pb-16 lg:grid-cols-12 lg:gap-6">
        <div className="lg:col-span-7">
          <p className="folio">
            Herbario · {code}
            {city ? ` · ${city}` : ""}
            {summary?.region ? ` · ${summary.region}` : ""}
          </p>
          <h1 className="mt-4 font-display text-display font-light tracking-[-0.03em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50]">
            {name}
          </h1>
          <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
            {stats ? (
              <>
                Catalogamos <strong className="font-medium text-ink">{stats.kpis.groups.toLocaleString("es-ES")} grupos</strong> activos con{" "}
                {stats.kpis.lines.toLocaleString("es-ES")} líneas de investigación
                {stats.top_areas[0] ? (
                  <>
                    ; el área más poblada es <em className="font-display italic text-ink">{stats.top_areas[0].label}</em>.
                  </>
                ) : (
                  "."
                )}
              </>
            ) : (
              "Las cifras de esta universidad no están disponibles ahora mismo. Los especímenes y las fuentes siguen accesibles."
            )}
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-6">
            <ButtonLink href={`/comparar?u=${encodeURIComponent(code)}`} arrow size="lg">
              Comparar con otra universidad
            </ButtonLink>
            {summary?.website && (
              <a href={summary.website} target="_blank" rel="noopener" className="text-sm text-ink underline decoration-rule underline-offset-4 hover:decoration-ink">
                Web oficial ↗
              </a>
            )}
          </div>
        </div>
        <CampusPlate image={img.hero ?? img.thumb} fallbackCredit={summary?.image_credit} priority className="lg:col-span-5" sizes="(min-width: 1024px) 38vw, 100vw" />
      </header>

      <Section number={1} kicker="Cifras" title="El herbario en números" id="cifras">
        <StatRow className="sm:grid-cols-3 lg:grid-cols-5">
          {KPI_FIELDS.map(({ key, label }) => {
            const v = stats?.kpis[key];
            return <Stat key={key} label={label} value={isPending(key, v) ? "—" : v!} note={isPending(key, v) ? "Aún no cargado" : undefined} />;
          })}
        </StatRow>
        {pendingKpis.length > 0 && stats && (
          <p className="mt-6 max-w-[60ch] text-sm text-ink-muted">
            {pendingKpis.map((k) => k.label.toLowerCase()).join(" y ")}: los recuentos se están incorporando desde los portales; «—» no
            significa cero.
          </p>
        )}
      </Section>

      <Section number={2} kicker="Distribución" title={<>Áreas y <em>objetivos</em></>} id="areas"
        intro="Grupos por área de conocimiento y líneas de investigación por Objetivo de Desarrollo Sostenible.">
        <div className="grid gap-14 xl:grid-cols-2 xl:gap-10">
          {stats?.top_areas.length ? (
            <LedgerBars items={stats.top_areas} caption="Grupos por área" />
          ) : (
            <EmptyNote>Sin áreas registradas todavía.</EmptyNote>
          )}
          {stats?.sdg.length ? <SdgSpectrum items={stats.sdg} /> : <EmptyNote>Las líneas aún no tienen ODS asignados.</EmptyNote>}
        </div>
      </Section>

      <Section number={3} kicker="Tipos de entidad" title="Cómo se organiza" id="tipos">
        {stats?.group_types.length ? (
          <LedgerBars
            items={stats.group_types}
            caption="Unidades por tipo"
            tone="ochre"
            formatLabel={(l) => GROUP_TYPE_LABEL[l as GroupType] ?? l}
          />
        ) : (
          <EmptyNote>Sin datos de tipos de entidad.</EmptyNote>
        )}
      </Section>

      <Section number={4} kicker="Especímenes" title={<>Los grupos más <em>activos</em></>} id="grupos"
        intro="Ordenados por líneas e investigadores. Cada ilustración se dibuja con los datos del grupo: hojas = líneas, raíces = investigadores.">
        {groups.length ? (
          <SpecimenGrid groups={groups} university={code} />
        ) : (
          <EmptyNote>No hemos podido cargar los grupos ahora mismo.</EmptyNote>
        )}
        <p className="mt-6">
          <ButtonLink href={`/explorar?university=${encodeURIComponent(code)}`} variant="quiet">
            Explorar todos los grupos de {code}
          </ButtonLink>
        </p>
      </Section>

      <Section number={5} kicker="Oportunidades" title="Convocatorias abiertas" id="oportunidades"
        intro="Becas, contratos y plazas vinculadas a grupos de esta universidad. Plazos vencidos excluidos.">
        {opportunities.length ? (
          <ul className="grid gap-6 md:grid-cols-2">
            {opportunities.map((o) => (
              <li key={o.id}>
                <Plate interactive folio={<span className="flex justify-between gap-3"><span>{OPP_TYPE[o.type] ?? o.type}</span>{o.status === "upcoming" && <span>Próxima</span>}</span>} className="h-full">
                  <h3 className="font-display text-xl leading-snug font-light">
                    <a href={o.url} target="_blank" rel="noopener" className="after:absolute after:inset-0 hover:text-chlorophyll">
                      {o.title}
                    </a>
                  </h3>
                  {o.organization && <p className="mt-2 text-sm text-ink-muted">{o.organization}</p>}
                  <p className="tabular mt-4 border-t border-dotted border-rule pt-2 font-mono text-xs text-ink">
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

      <Section number={6} kicker="Procedencia" title="Fuentes y actualización" id="fuentes">
        <dl className="grid max-w-3xl gap-x-6 gap-y-4 sm:grid-cols-[12rem_1fr]">
          <dt className="folio pt-0.5">Recolección más reciente</dt>
          <dd className="tabular font-mono text-sm">{latest ? dateFmt.format(new Date(latest)) : "—"}</dd>
          <dt className="folio pt-0.5">Grupos e investigadores</dt>
          <dd className="text-sm text-ink-muted">
            Portales oficiales de investigación de la universidad; cada ficha de grupo enlaza su fuente.
          </dd>
          {summary?.website && (
            <>
              <dt className="folio pt-0.5">Web institucional</dt>
              <dd className="text-sm">
                <a href={summary.website} target="_blank" rel="noopener" className="underline decoration-rule underline-offset-2 hover:decoration-ink">
                  {summary.website.replace(/^https?:\/\//, "").replace(/\/$/, "")}
                </a>
              </dd>
            </>
          )}
          {summary?.ror_id && (
            <>
              <dt className="folio pt-0.5">ROR</dt>
              <dd className="tabular font-mono text-sm">
                <a href={summary.ror_id.startsWith("http") ? summary.ror_id : `https://ror.org/${summary.ror_id}`} target="_blank" rel="noopener" className="underline decoration-rule underline-offset-2 hover:decoration-ink">
                  {summary.ror_id.replace(/^https?:\/\/ror\.org\//, "")}
                </a>
              </dd>
            </>
          )}
          <dt className="folio pt-0.5">Método</dt>
          <dd className="text-sm text-ink-muted">
            Solo grupos activos y no duplicados. Son recuentos de volumen, no indicadores de calidad.{" "}
            {!stats && <Tag tone="oxide" className="ml-1">Cifras no disponibles</Tag>}
          </dd>
        </dl>
      </Section>
    </article>
  );
}
