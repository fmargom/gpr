import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { ButtonLink, catalogCode, HerbariumLabel, Section, SpecimenLoupe, Stat, StatRow, Tag } from "@/components/ui";
import { apiBaseUrl } from "@/lib/api";
import { getGroupBundle, roleOf, sdgOf, sortedMembers } from "@/lib/groups";
import {
  funderLabel,
  GROUP_TYPE_LABEL,
  LANGUAGE_LABEL,
  OPPORTUNITY_TYPE_LABEL,
  ROLE_LABEL,
  SDG_LABEL,
  UNIT_TYPE_LABEL,
  unitLabel,
} from "@/lib/labels";
import type { GroupType, OpportunitiesResponse, Opportunity } from "@/types/domain";

// SCRUM-117: ficha de grupo como lámina botánica. Datos de la API (GET /groups/{id}, SCRUM-127) con respaldo en
// la lectura directa de Supabase si la API falla, y oportunidades de GET /groups/{id}/opportunities.
export const dynamic = "force-dynamic";

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ volver?: string }> };

const loadGroup = cache(async (rawId: string) => {
  const id = Number(rawId);
  if (!Number.isSafeInteger(id) || id <= 0) return null;
  return getGroupBundle(id);
});

/** Oportunidades abiertas del grupo. Si la API no responde a tiempo, la sección se omite. */
async function getOpportunities(id: number): Promise<Opportunity[]> {
  try {
    const res = await fetch(`${apiBaseUrl()}/groups/${id}/opportunities?limit=6`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return [];
    return ((await res.json()) as OpportunitiesResponse).items ?? [];
  } catch {
    return [];
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  try {
    const bundle = await loadGroup((await params).id);
    return { title: bundle ? bundle.group.name : "Grupo no encontrado" };
  } catch {
    return { title: "Ficha de grupo" };
  }
}

const dateFmt = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Madrid" });

export default async function GroupPage({ params, searchParams }: Props) {
  const bundle = await loadGroup((await params).id);
  // Solo rutas internas del explorador (evita redirecciones abiertas).
  const volver = (await searchParams).volver;
  const backHref = volver?.startsWith("/explorar?") ? volver : "/explorar";
  if (!bundle) notFound();

  const { group, publications, projects, lineSdgs, lineKeywords, unit, projectsNote } = bundle;
  // SCRUM-136: «Departamento X · Escuela Y» (unidad organizativa y la unidad de la que depende)
  const unitText = unit ? unitLabel(unit.name, unit.parent?.name) : null;
  const opportunities = await getOpportunities(group.id);

  const members = sortedMembers(group);
  const lines = group.research_line;
  const university = group.university;
  const typeLabel = GROUP_TYPE_LABEL[group.group_type as GroupType] ?? group.group_type;
  const { sdg, sdgs } = sdgOf(lines.map((l) => ({ sdg: lineSdgs.get(l.id) })));
  const code = catalogCode(university?.code ?? "GPR", group.area ?? typeLabel, group.id);
  const specimen = {
    id: group.id,
    lines: lines.length,
    researchers: members.length,
    publications: publications.total,
    sdg,
    active: group.active,
  };

  let n = 0;
  const next = () => ++n;

  return (
    <article className="mx-auto max-w-[88rem] px-4 pt-8 sm:px-8 sm:pt-12">
      <nav aria-label="Migas" className="folio flex flex-wrap gap-x-3 gap-y-1 text-ink-subtle">
        <Link href={backHref} className="underline decoration-rule underline-offset-4 hover:text-ink">
          ← Colección
        </Link>
        <span aria-hidden>/</span>
        <span className="tabular font-mono">{code}</span>
      </nav>

      {/* Lámina: espécimen a un lado, etiqueta y datos al otro */}
      <header className="mt-6 grid gap-10 pb-20 lg:grid-cols-12 lg:gap-6 sm:pb-28">
        <div className="relative border border-rule bg-paper-deep p-6 sm:p-10 lg:col-span-6">
          <span className="folio absolute left-4 top-3 text-ink-subtle">Lámina {group.id}</span>
          {!group.active && (
            <Tag className="absolute right-4 top-3" tone="oxide">
              En reposo · no figura en la fuente
            </Tag>
          )}
          <SpecimenLoupe data={specimen} figure={group.id} annotated className="mx-auto max-w-[22rem]" />
        </div>

        <div className="flex flex-col lg:col-span-6 lg:pl-6">
          <p className="folio text-ink-subtle">
            {typeLabel}
            {group.language ? ` · ${LANGUAGE_LABEL[group.language] ?? group.language}` : ""}
          </p>
          <h1 className="mt-3 font-display text-[clamp(2.25rem,1.4rem+3vw,4.5rem)] leading-[0.98] font-light tracking-[-0.03em] text-balance text-ink [font-variation-settings:'opsz'_144,'SOFT'_50]">
            {group.name}
            {group.acronym && <em className="block text-chlorophyll">{group.acronym}</em>}
          </h1>

          {unitText && (
            <p className="mt-4 max-w-[60ch] text-[0.9375rem] text-ink-muted">
              <span className="folio mr-2 text-ink-subtle">{UNIT_TYPE_LABEL[unit!.type] ?? "Unidad"}</span>
              {unitText}
            </p>
          )}

          <HerbariumLabel
            className="mt-8 w-full max-w-md"
            code={code}
            name={group.name}
            university={university ? `${university.name} · ${university.city}` : "—"}
            area={group.area ?? undefined}
            retrievedAt={group.retrieved_at}
            sourceUrl={group.official_url || group.source_url}
            sourceLabel={hostname(group.official_url || group.source_url)}
          />

          <StatRow className="mt-10 sm:grid-cols-4">
            <Stat value={lines.length} label="Líneas" />
            <Stat value={members.length || "—"} label="Investig." />
            <Stat value={publications.total || "—"} label="Public." />
            <Stat value={projects.length || "—"} label="Proyectos" />
          </StatRow>

          <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-4">
            <ButtonLink href={`/chat?${new URLSearchParams({ q: `Háblame del grupo ${group.name}${university ? ` (${university.code})` : ""}` })}`} arrow>
              Preguntar al asistente
            </ButtonLink>
            <ButtonLink href={`/comparar?ids=${group.id}`} variant="ink">
              Comparar con…
            </ButtonLink>
            {group.website && group.website !== group.official_url && (
              <a
                href={group.website}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[0.9375rem] underline decoration-chlorophyll underline-offset-4 hover:text-chlorophyll"
              >
                Web del grupo<span className="sr-only"> (se abre en una pestaña nueva)</span>
                <span aria-hidden> ↗</span>
              </a>
            )}
          </div>
        </div>
      </header>

      {group.description && (
        <Section number={next()} kicker="Descripción" title={<>Qué <em>estudia</em></>}>
          <p className="max-w-[66ch] whitespace-pre-line text-lg leading-relaxed text-ink">{group.description}</p>
          {group.parent_unit && !unitText && <p className="folio mt-6 text-ink-subtle">Pertenece a · {group.parent_unit}</p>}
        </Section>
      )}

      <Section
        number={next()}
        kicker="Hojas"
        id="lineas"
        title={<>Líneas de <em>investigación</em></>}
        intro={lines.length === 0 ? "La fuente no publica líneas de investigación para este grupo." : undefined}
      >
        {lines.length > 0 && (
          <ol className="border-t border-rule">
            {lines.map((l, i) => {
              const ls = lineSdgs.get(l.id) ?? [];
              const kws = lineKeywords.get(l.id) ?? [];
              return (
                <li key={l.id} className="grid grid-cols-[3rem_1fr] gap-x-4 border-b border-rule py-5 sm:grid-cols-[4rem_1fr_auto]">
                  <span className="tabular font-mono text-sm text-ink-subtle">{String(i + 1).padStart(2, "0")}</span>
                  <div className="min-w-0">
                    <p className="font-display text-xl leading-snug text-ink">{l.name}</p>
                    {l.category && <p className="folio mt-1 text-ink-subtle">{l.category}</p>}
                    {l.description && <p className="mt-2 max-w-[66ch] text-ink-muted">{l.description}</p>}
                    {kws.length > 0 && (
                      <ul aria-label="Palabras clave" className="mt-3 flex flex-wrap gap-1.5">
                        {kws.map((k) => (
                          <li key={k}>
                            <Tag>{k}</Tag>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                  {ls.length > 0 && (
                    <div className="col-start-2 mt-3 flex flex-wrap gap-1.5 sm:col-start-auto sm:mt-0">
                      {ls.map((s) => (
                        <Tag key={s} title={SDG_LABEL[s]}>
                          ODS {s}
                        </Tag>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </Section>

      <Section
        number={next()}
        kicker="Raíces"
        id="investigadores"
        title={<>Créditos del <em>grupo</em></>}
        intro={
          members.length === 0
            ? `La fuente no publica los investigadores de este ${typeLabel.toLowerCase()}. Consulta la ficha oficial.`
            : undefined
        }
      >
        {members.length > 0 && (
          <dl className="columns-1 gap-x-10 sm:columns-2 xl:columns-3">
            {members.map(({ role, researcher: r }) => {
              const roleLabel =
                [roleOf(role) === "director" ? ROLE_LABEL.director : null, r!.position].filter(Boolean).join(" · ") ||
                ROLE_LABEL[roleOf(role)];
              return (
                <div key={r!.id} className="flex break-inside-avoid items-baseline gap-2 border-b border-dotted border-rule py-2.5">
                  <dt className="folio shrink-0 text-ink-subtle">{roleLabel}</dt>
                  <span aria-hidden className="flex-1" />
                  <dd className="text-right text-ink">
                    {r!.profile_url ? (
                      <a href={r!.profile_url} target="_blank" rel="noopener noreferrer" className="hover:text-chlorophyll hover:underline">
                        {r!.full_name}
                      </a>
                    ) : (
                      r!.full_name
                    )}
                    {r!.orcid && (
                      <a
                        href={`https://orcid.org/${r!.orcid.replace(/^https?:\/\/orcid\.org\//, "")}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="ml-2 font-mono text-xs text-chlorophyll underline underline-offset-2"
                      >
                        ORCID<span className="sr-only"> de {r!.full_name}</span>
                      </a>
                    )}
                  </dd>
                </div>
              );
            })}
          </dl>
        )}
      </Section>

      {publications.items.length > 0 && (
        <Section
          number={next()}
          kicker="Anillos · OpenAlex"
          id="publicaciones"
          title={<>Publicaciones <em>recientes</em></>}
          intro={`${publications.total.toLocaleString("es-ES")} publicaciones asociadas en OpenAlex; estas son las más recientes.`}
        >
          <ol className="border-t border-rule">
            {publications.items.map((p) => {
              const href = p.doi ? `https://doi.org/${p.doi}` : p.url;
              return (
                <li key={p.id} className="grid grid-cols-[3.5rem_1fr] gap-x-4 border-b border-rule py-4">
                  <span className="tabular font-mono text-sm text-ink">{p.year ?? "s. f."}</span>
                  <div className="min-w-0">
                    {href ? (
                      <a href={href} target="_blank" rel="noopener noreferrer" className="text-ink underline decoration-rule underline-offset-4 hover:decoration-chlorophyll">
                        {p.title}
                        <span className="sr-only"> (se abre en una pestaña nueva)</span>
                      </a>
                    ) : (
                      <span className="text-ink">{p.title}</span>
                    )}
                    <p className="folio mt-1 text-ink-subtle">
                      {[p.venue, p.cited_by_count ? `${p.cited_by_count} citas` : null].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        </Section>
      )}

      {projects.length > 0 && (
        <Section
          number={next()}
          kicker="CORDIS"
          id="proyectos"
          title={<>Proyectos <em>relacionados</em></>}
          intro={
            projectsNote ??
            "Vinculados automáticamente desde CORDIS. La asociación acierta en torno al 73 % de los casos: compruébalo en la fuente."
          }
        >
          <ul className="grid gap-6 sm:grid-cols-2">
            {projects.map((p) => (
              <li key={p.id} className="border-t border-ink pt-3">
                <p className="folio text-ink-subtle">
                  {[p.acronym, p.funder ? null : p.programme, years(p.start_date, p.end_date)].filter(Boolean).join(" · ")}
                </p>
                <p className="mt-2 text-ink">
                  {p.url ? (
                    <a href={p.url} target="_blank" rel="noopener noreferrer" className="underline decoration-rule underline-offset-4 hover:decoration-chlorophyll">
                      {p.title}
                      <span className="sr-only"> (se abre en una pestaña nueva)</span>
                    </a>
                  ) : (
                    p.title
                  )}
                </p>
                {funderLabel(p.funder, p.programme) && (
                  <p className="mt-2 text-sm text-ink-muted">
                    <span className="folio mr-2 text-ink-subtle">Financia</span>
                    {funderLabel(p.funder, p.programme)}
                  </p>
                )}
                {p.role === "coordinator" && <Tag className="mt-2">Coordina</Tag>}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {opportunities.length > 0 && (
        <Section
          number={next()}
          kicker="Semillas"
          id="oportunidades"
          title={<>Oportunidades <em>abiertas</em></>}
          intro="Convocatorias abiertas o próximas afines a este grupo. La afinidad es orientativa: revisa los requisitos en la fuente."
        >
          <ul className="border-t border-rule">
            {opportunities.map((o) => (
              <li key={o.id} className="grid gap-x-6 gap-y-1 border-b border-rule py-4 sm:grid-cols-[1fr_auto] sm:items-baseline">
                <div className="min-w-0">
                  <a href={o.url} target="_blank" rel="noopener noreferrer" className="text-ink underline decoration-rule underline-offset-4 hover:decoration-chlorophyll">
                    {o.title}
                    <span className="sr-only"> (se abre en una pestaña nueva)</span>
                  </a>
                  <p className="text-sm text-ink-muted">{[o.organization, o.location].filter(Boolean).join(" · ")}</p>
                  {o.eligibility_summary && <p className="mt-1 max-w-[66ch] text-sm text-ink-muted">{o.eligibility_summary}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Tag tone={o.status === "open" ? "chlorophyll" : "outline"}>{OPPORTUNITY_TYPE_LABEL[o.type] ?? o.type}</Tag>
                  {o.uncertainty && (
                    <Tag tone={o.uncertainty === "alta" ? "oxide" : "outline"}>Incertidumbre {o.uncertainty}</Tag>
                  )}
                  <span className="tabular font-mono text-xs text-ink-subtle">
                    {o.deadline ? `Plazo ${dateFmt.format(new Date(o.deadline))}` : "Sin plazo"}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {sdgs.length > 0 && (
        <Section number={next()} kicker="Agenda 2030" id="ods" title={<>Objetivos de <em>desarrollo</em> sostenible</>}>
          <ul className="flex flex-wrap gap-2">
            {sdgs.map((s) => (
              <li key={s}>
                <Tag tone={s === sdg ? "chlorophyll" : "outline"}>
                  ODS {s} · {SDG_LABEL[s]}
                </Tag>
              </li>
            ))}
          </ul>
          <p className="folio mt-4 text-ink-subtle">Clasificación automática de sus líneas · el dominante tiñe el espécimen</p>
        </Section>
      )}
    </article>
  );
}

function years(start: string | null, end: string | null) {
  const a = start?.slice(0, 4);
  const b = end?.slice(0, 4);
  return a && b ? `${a}–${b}` : (a ?? b ?? null);
}

function hostname(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "Portal oficial";
  }
}
