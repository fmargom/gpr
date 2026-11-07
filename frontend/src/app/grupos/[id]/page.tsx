import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";
import Link from "next/link";
import { getGroupDetail, roleOf, sortedMembers } from "@/lib/groups";
import { GROUP_TYPE_LABEL, LANGUAGE_LABEL, ROLE_LABEL } from "@/lib/labels";
import type { GroupType } from "@/types/domain";

// SCRUM-65: detalle de grupo. Una sola consulta a Supabase (supabase-js) con líneas e investigadores embebidos.
export const dynamic = "force-dynamic";

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ volver?: string }> };

const loadGroup = cache(async (rawId: string) => {
  const id = Number(rawId);
  if (!Number.isSafeInteger(id) || id <= 0) return null;
  return getGroupDetail(id);
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  try {
    const group = await loadGroup((await params).id);
    return { title: group ? group.name : "Grupo no encontrado" };
  } catch {
    return { title: "Detalle de grupo" };
  }
}

export default async function GroupPage({ params, searchParams }: Props) {
  const group = await loadGroup((await params).id);
  // Solo rutas internas del explorador (evita redirecciones abiertas).
  const volver = (await searchParams).volver;
  const backHref = volver?.startsWith("/explorar?") ? volver : "/explorar";
  if (!group) notFound();

  const members = sortedMembers(group);
  const lines = group.research_line;
  const university = group.university;
  const typeLabel = GROUP_TYPE_LABEL[group.group_type as GroupType] ?? group.group_type;
  const retrieved = new Date(group.retrieved_at).toLocaleDateString("es-ES", { dateStyle: "long" });

  return (
    <article className="mx-auto max-w-4xl px-4 py-8">
      <nav aria-label="Migas" className="text-sm text-subtle">
        <Link href={backHref} className="hover:text-ink hover:underline">
          ← Volver a los resultados
        </Link>
      </nav>

      <header className="mt-4">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {university && (
            <span className="rounded-full bg-brand-soft px-2 py-0.5 font-medium text-brand-strong">
              {university.code}
            </span>
          )}
          <span className="rounded-full bg-surface px-2 py-0.5 text-muted">{typeLabel}</span>
          {group.language && <span className="text-subtle">{LANGUAGE_LABEL[group.language] ?? group.language}</span>}
        </div>
        <h1 className="mt-2 text-2xl font-bold leading-tight text-ink sm:text-3xl">
          {group.name}
          {group.acronym && <span className="font-normal text-subtle"> ({group.acronym})</span>}
        </h1>
        {university && (
          <p className="mt-1 text-muted">
            {university.name} · {university.city}
          </p>
        )}
        <div className="mt-4 flex flex-wrap gap-3">
          <a
            href={group.official_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-strong"
          >
            Ficha oficial ↗
          </a>
          {group.website && group.website !== group.official_url && (
            <a
              href={group.website}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-lg border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-surface"
            >
              Web del grupo ↗
            </a>
          )}
        </div>
      </header>

      <Section title="Resumen">
        {group.description ? (
          <p className="whitespace-pre-line leading-relaxed text-ink">{group.description}</p>
        ) : (
          <Missing>La fuente no publica una descripción de este grupo.</Missing>
        )}
        <dl className="mt-4 grid gap-x-6 gap-y-3 sm:grid-cols-2">
          <Fact label="Área temática" value={group.area} />
          <Fact label="Unidad a la que pertenece" value={group.parent_unit} />
          <Fact label="Líneas de investigación" value={String(lines.length)} />
          <Fact label="Investigadores" value={members.length ? String(members.length) : null} />
        </dl>
      </Section>

      <Section title={`Líneas de investigación (${lines.length})`}>
        {lines.length === 0 ? (
          <Missing>No hay líneas de investigación publicadas para este grupo.</Missing>
        ) : (
          <ul className="divide-y divide-line rounded-xl border border-line">
            {lines.map((l) => (
              <li key={l.id} className="p-4">
                <p className="font-medium text-ink">{l.name}</p>
                {l.category && <p className="mt-0.5 text-xs text-subtle">{l.category}</p>}
                {l.description && <p className="mt-1 text-sm leading-relaxed text-muted">{l.description}</p>}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={`Investigadores${members.length ? ` (${members.length})` : ""}`}>
        {members.length === 0 ? (
          <Missing>
            La fuente no publica los investigadores de este {typeLabel.toLowerCase()}. Consulta la ficha oficial.
          </Missing>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {members.map(({ role, researcher: r }) => (
              <li key={r!.id} className="rounded-lg border border-line p-3">
                <p className="font-medium text-ink">
                  {r!.profile_url ? (
                    <a href={r!.profile_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                      {r!.full_name}
                    </a>
                  ) : (
                    r!.full_name
                  )}
                </p>
                <p className="text-sm text-muted">
                  {[roleOf(role) === "director" ? ROLE_LABEL.director : null, r!.position]
                    .filter(Boolean)
                    .join(" · ") || ROLE_LABEL[roleOf(role)]}
                </p>
                {r!.orcid && (
                  <a
                    href={`https://orcid.org/${r!.orcid.replace(/^https?:\/\/orcid\.org\//, "")}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-brand hover:underline"
                  >
                    ORCID
                  </a>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <footer className="mt-10 border-t border-line pt-4 text-xs text-subtle">
        Datos obtenidos de{" "}
        <a href={group.source_url} target="_blank" rel="noopener noreferrer" className="underline">
          {hostname(group.source_url)}
        </a>{" "}
        el {retrieved}.
      </footer>
    </article>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="mb-3 text-lg font-semibold text-ink">{title}</h2>
      {children}
    </section>
  );
}

function Fact({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-subtle">{label}</dt>
      <dd className={value ? "text-ink" : "italic text-subtle"}>{value ?? "No disponible"}</dd>
    </div>
  );
}

function Missing({ children }: { children: React.ReactNode }) {
  return <p className="rounded-lg bg-surface p-4 text-sm italic text-subtle">{children}</p>;
}

function hostname(url: string) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}
