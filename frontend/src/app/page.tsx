import Link from "next/link";
import { ButtonLink, Plate, Reveal, RevealItem, Section, Stat, StatRow, Tag } from "@/components/ui";
import { SpecimenField } from "@/components/landing/SpecimenField";
import { getFieldSpecimens, getOpenOpportunities, getUniversities } from "@/lib/landing";
import { EXAMPLE_QUERIES } from "@/lib/labels";
import type { OpportunityType } from "@/types/domain";

// SCRUM-115: portada Herbario. Datos reales cacheados 1 h; si la API duerme, cada bloque muestra su estado vacío.
export const revalidate = 3600;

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

const dateFmt = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Madrid" });

function daysLeft(deadline: string): number {
  const end = new Date(`${deadline}T23:59:59+01:00`).getTime();
  return Math.ceil((end - Date.now()) / 86_400_000);
}

const STEPS = [
  {
    n: "i",
    title: "Describe tu tema",
    text: "Con tus palabras, en castellano, valenciano o inglés. No hace falta conocer el nombre de ningún grupo.",
  },
  {
    n: "ii",
    title: "Te mostramos quién lo investiga",
    text: "Grupos y líneas ordenados por afinidad, con la razón de cada coincidencia y su lámina ilustrada con datos reales.",
  },
  {
    n: "iii",
    title: "Compara y da el paso",
    text: "Contrasta universidades y grupos, consulta oportunidades abiertas y escribe a quien dirige la línea.",
  },
];

export default async function HomePage() {
  const [specimens, universities, opportunities] = await Promise.all([
    getFieldSpecimens(12),
    getUniversities(),
    getOpenOpportunities(4),
  ]);
  const totals = universities?.reduce(
    (acc, u) => ({
      groups: acc.groups + (u.stats?.kpis.groups ?? u.groups),
      lines: acc.lines + (u.stats?.kpis.lines ?? 0),
      researchers: acc.researchers + (u.stats?.kpis.researchers ?? 0),
    }),
    { groups: 0, lines: 0, researchers: 0 },
  );

  return (
    <div className="mx-auto max-w-[88rem] px-4 sm:px-8">
      {/* ---------- Portada ---------- */}
      <section aria-labelledby="portada" className="grid-lines relative -mx-4 px-4 pt-10 pb-20 sm:-mx-8 sm:px-8 sm:pt-14 sm:pb-28">
        <p className="folio text-ink-subtle">
          Herbarium GPR · Orientador de investigación universitaria
          {totals ? (
            <span className="tabular"> · {universities!.length} universidades · {totals.groups.toLocaleString("es-ES")} grupos</span>
          ) : null}
        </p>
        <h1
          id="portada"
          className="mt-10 max-w-[13ch] font-display text-display-xl font-light tracking-[-0.035em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50,'WONK'_1] sm:mt-14"
        >
          Encuentra dónde <em className="text-chlorophyll">crece</em> lo que quieres investigar.
        </h1>
        <div className="mt-12 sm:mt-16">
          <SpecimenField specimens={specimens} suggestions={EXAMPLE_QUERIES.slice(0, 4)} />
        </div>
      </section>

      {/* ---------- 01 Cómo funciona ---------- */}
      <Section
        number={1}
        id="como-funciona"
        kicker="Cómo funciona"
        title={<>De una frase a <em>un grupo</em> con nombre y apellidos.</>}
        intro="GPR lee los portales de investigación de las universidades y los ordena por lo que de verdad investigan."
      >
        <Reveal as="ol" className="grid gap-px border border-rule bg-rule md:grid-cols-3">
          {STEPS.map((s) => (
            <RevealItem as="li" key={s.n} className="bg-paper p-6 sm:p-8">
              <span className="tabular font-mono text-sm text-chlorophyll">{s.n}.</span>
              <h3 className="mt-6 font-display text-2xl leading-tight font-light [font-variation-settings:'opsz'_48]">{s.title}</h3>
              <p className="mt-3 max-w-[38ch] text-ink-muted">{s.text}</p>
            </RevealItem>
          ))}
        </Reveal>
        <div className="mt-8 flex flex-wrap gap-x-8 gap-y-3">
          <ButtonLink href="/explorar" variant="ink" arrow>
            Abrir el explorador
          </ButtonLink>
          <ButtonLink href="/chat" variant="quiet">
            Hablar con el asistente
          </ButtonLink>
        </div>
      </Section>

      {/* ---------- 02 Universidades ---------- */}
      <Section
        number={2}
        id="universidades"
        kicker="Universidades"
        title={<>El herbario, <em>por procedencia.</em></>}
        intro="Recuentos de grupos activos, líneas e investigadores, sin duplicados entre fuentes."
      >
        {universities && totals ? (
          <>
            <StatRow className="sm:grid-cols-3">
              <Stat size="lg" value={totals.groups} label="Grupos activos" />
              <Stat size="lg" value={totals.lines} label="Líneas de investigación" />
              <Stat size="lg" value={totals.researchers} label="Investigadores" note="Sumados por universidad" />
            </StatRow>
            <Reveal as="ul" className="mt-14 border-t border-ink">
              {universities.map((u) => (
                <RevealItem as="li" key={u.code} className="border-b border-rule">
                  <Link
                    href={`/universidades/${u.code.toLowerCase()}`}
                    className="group/u grid grid-cols-[4.5rem_1fr_auto] items-baseline gap-4 py-4 transition-colors hover:text-chlorophyll sm:grid-cols-[6rem_1fr_8rem_8rem_auto]"
                  >
                    <span className="tabular font-mono text-sm">{u.code}</span>
                    <span className="font-display text-xl leading-tight font-light [font-variation-settings:'opsz'_36]">
                      {u.name}
                      <span className="folio ml-3 hidden text-ink-subtle md:inline">{u.city}</span>
                    </span>
                    <span className="tabular hidden text-right font-mono text-sm text-ink-muted sm:block">
                      {(u.stats?.kpis.groups ?? u.groups).toLocaleString("es-ES")} <span className="folio">grupos</span>
                    </span>
                    <span className="tabular hidden text-right font-mono text-sm text-ink-muted sm:block">
                      {u.stats ? (
                        <>
                          {u.stats.kpis.lines.toLocaleString("es-ES")} <span className="folio">líneas</span>
                        </>
                      ) : (
                        "—"
                      )}
                    </span>
                    <span aria-hidden className="transition-transform duration-300 ease-[var(--ease-leaf)] group-hover/u:translate-x-1">
                      →
                    </span>
                  </Link>
                </RevealItem>
              ))}
            </Reveal>
          </>
        ) : (
          <Unavailable what="Las cifras por universidad" />
        )}
        <div className="mt-8">
          <ButtonLink href="/universidades" variant="quiet" arrow>
            Ver todas las universidades
          </ButtonLink>
        </div>
      </Section>

      {/* ---------- 03 Oportunidades ---------- */}
      <Section
        number={3}
        id="oportunidades"
        kicker="Oportunidades abiertas"
        title={<>Plazas que <em>florecen</em> ahora.</>}
        intro="Contratos, becas y doctorados con plazo abierto, por fecha de cierre. Siempre con enlace a la convocatoria."
      >
        {opportunities === null ? (
          <Unavailable what="Las convocatorias" />
        ) : opportunities.length === 0 ? (
          <p className="max-w-[60ch] border-t border-rule pt-4 text-ink-muted">
            Ahora mismo no hay convocatorias abiertas registradas. El asistente te avisa de las próximas cuando le cuentas tu perfil.
          </p>
        ) : (
          <Reveal as="ul" className="grid gap-6 md:grid-cols-2">
            {opportunities.map((o) => {
              const left = o.deadline ? daysLeft(o.deadline) : null;
              return (
                <RevealItem as="li" key={o.id} className="h-full">
                  <Plate interactive folio={`${OPP_TYPE[o.type]}${o.level ? ` · ${o.level}` : ""}`} className="flex h-full flex-col">
                    <h3 className="font-display text-xl leading-snug font-light [font-variation-settings:'opsz'_36]">
                      <a
                        href={o.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="after:absolute after:inset-0 hover:text-chlorophyll"
                      >
                        {o.title}
                        <span className="sr-only"> (se abre en una pestaña nueva)</span>
                      </a>
                    </h3>
                    {o.organization && <p className="mt-2 text-sm text-ink-muted">{o.organization}</p>}
                    <div className="mt-auto flex flex-wrap items-center gap-3 pt-6">
                      {o.deadline ? (
                        <>
                          <span className="folio text-ink-subtle">Plazo</span>
                          <time dateTime={o.deadline} className="tabular font-mono text-sm">
                            {dateFmt.format(new Date(`${o.deadline}T12:00:00`))}
                          </time>
                          {left !== null && left >= 0 && (
                            <Tag tone={left <= 7 ? "oxide" : "chlorophyll"}>
                              {left === 0 ? "Cierra hoy" : `${left} ${left === 1 ? "día" : "días"}`}
                            </Tag>
                          )}
                        </>
                      ) : (
                        <span className="folio text-ink-subtle">Sin plazo publicado</span>
                      )}
                      {o.location && <span className="folio ml-auto text-ink-subtle">{o.location}</span>}
                    </div>
                  </Plate>
                </RevealItem>
              );
            })}
          </Reveal>
        )}
        <div className="mt-8">
          <ButtonLink href={`/chat?${new URLSearchParams({ q: "¿Qué oportunidades abiertas encajan con mi perfil?" })}`} variant="quiet" arrow>
            Pregunta al asistente por las que encajan contigo
          </ButtonLink>
        </div>
      </Section>

      {/* ---------- 04 Fuentes ---------- */}
      <Section
        number={4}
        id="fuentes"
        kicker="Fuentes y trazabilidad"
        title={<>Cada dato <em>cita</em> su fuente.</>}
        intro="Somos un índice, no la fuente. Lo que ves se ha recolectado de páginas públicas y puede estar desactualizado: por eso cada ficha dice de dónde viene y cuándo se tomó."
      >
        <dl className="grid gap-px border border-rule bg-rule sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Procedencia", "Portales oficiales de investigación y CRIS de cada universidad. Enlace en cada ficha."],
            ["Recolección", "Fecha de lectura (retrieved_at) visible en la etiqueta de herbario de cada grupo."],
            ["Sin inventos", "El asistente solo cita grupos y líneas que existen en la base; si no sabe, lo dice."],
            ["Límites", "Algunas universidades publican por instituto o departamento, no por grupo; lo indicamos."],
          ].map(([k, v]) => (
            <div key={k} className="bg-paper p-6">
              <dt className="folio text-ink">{k}</dt>
              <dd className="mt-3 text-ink-muted">{v}</dd>
            </div>
          ))}
        </dl>
      </Section>

      {/* ---------- CTA ---------- */}
      <section aria-labelledby="cta" className="border-t border-ink pt-16 pb-24 sm:pt-24 sm:pb-32">
        <p className="folio text-ink-subtle">Fin de la lámina</p>
        <h2
          id="cta"
          className="mt-6 max-w-[16ch] font-display text-display font-light tracking-[-0.03em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50]"
        >
          Tu tema ya tiene <em className="text-chlorophyll">un lugar</em> donde crecer.
        </h2>
        <div className="mt-10 flex flex-wrap items-center gap-x-8 gap-y-4">
          <ButtonLink href="/chat" size="lg" arrow>
            Empezar con el asistente
          </ButtonLink>
          <ButtonLink href="/explorar" variant="quiet">
            o explorar por tu cuenta
          </ButtonLink>
        </div>
      </section>
    </div>
  );
}

function Unavailable({ what }: { what: string }) {
  return (
    <div role="status" className="flex items-start gap-5 border-t border-rule pt-5">
      <svg aria-hidden viewBox="0 0 40 56" className="h-12 w-9 shrink-0 text-ink-subtle" fill="none" stroke="currentColor" strokeWidth="1">
        <path d="M20 54V22" />
        <path d="M20 30c-8-1-12-7-12-13 7 0 12 5 12 13Z" className="[animation:germinate_2.4s_infinite]" />
        <path d="M8 54h24" strokeDasharray="2 3" />
      </svg>
      <p className="max-w-[56ch] text-ink-muted">
        {what} están germinando: el servidor de datos se está despertando. Vuelve en un minuto; la búsqueda funciona igualmente.
      </p>
    </div>
  );
}
