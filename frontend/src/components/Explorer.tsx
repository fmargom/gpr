"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { UniversityLogo } from "./UniversityLogo";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Button, cn, GerminatingPlate, Plate, Reveal, RevealItem, Tag } from "@/components/ui";
import { ApiError, type SearchMode, type SearchResult, searchGroups } from "@/lib/api";
import { getSpecimenSummaries } from "@/lib/groups";
import {
  CITIES,
  EXAMPLE_QUERIES,
  GROUP_TYPE_FILTERS,
  GROUP_TYPE_LABEL,
  SDG_LABEL,
  SEARCH_MODES,
  UNIVERSITIES,
  unitLabel,
} from "@/lib/labels";
import type { GroupSpecimenSummary } from "@/types/domain";
import { SearchBox } from "./SearchBox";

/** Especímenes por tanda de «cargar más» (máximo que admite GET /search). */
const BATCH = 24;
/** Pasado este tiempo se avisa de que el backend puede estar arrancando (plan gratuito de Render, R-11). */
const SLOW_MS = 4000;

type Load =
  | { status: "idle" }
  | { status: "loading"; slow: boolean }
  | { status: "error"; message: string }
  | { status: "ok"; query: string; mode: SearchMode; total: number; results: SearchResult[]; more: "idle" | "loading" | "error" };

/** Filtros del fichero: todos los resuelve el backend (GET /search, SCRUM-127) y cambian la consulta. */
const SERVER_FILTERS = ["university", "city", "type", "area", "sdg", "unit", "active"] as const;

/** Resumen del espécimen a partir del propio resultado de /search (SCRUM-127); null si el backend no lo trae. */
function summaryOf(r: SearchResult): GroupSpecimenSummary | null {
  if (r.n_lines == null) return null;
  return {
    id: r.group_id,
    area: r.area ?? null,
    active: r.active ?? true,
    lines: r.n_lines,
    researchers: r.n_researchers ?? 0,
    publications: r.n_publications ?? 0,
    sdg: r.dominant_sdg ?? null,
    sdgs: r.sdgs ?? [],
  };
}

export function Explorer() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  const q = (params.get("q") ?? "").trim();
  const universities = params.getAll("university");
  const cities = params.getAll("city");
  const types = params.getAll("type");
  const areas = params.getAll("area");
  const sdgs = params.getAll("sdg").map(Number).filter(Boolean);
  // SCRUM-136: unidad organizativa (organizational_unit.id)
  const units = params.getAll("unit").map(Number).filter((n) => Number.isSafeInteger(n) && n > 0);
  const onlyActive = params.get("active") === "1";
  const view: "grid" | "list" = params.get("vista") === "lista" ? "list" : "grid";
  const modeParam = params.get("mode");
  const mode: SearchMode = SEARCH_MODES.some((m) => m.value === modeParam) ? (modeParam as SearchMode) : "hybrid";

  // La consulta al backend depende de q, modo y los filtros del fichero.
  const serverKey = JSON.stringify([q, mode, universities, cities, types, areas, sdgs, units, onlyActive]);
  const searchParams = {
    q,
    university: universities,
    city: cities,
    groupType: types,
    area: areas,
    sdg: sdgs,
    unitId: units,
    active: onlyActive ? true : undefined,
    mode,
    limit: BATCH,
  };

  const [load, setLoad] = useState<Load>({ status: "idle" });
  const [summaries, setSummaries] = useState<Map<number, GroupSpecimenSummary>>(new Map());
  const [retry, setRetry] = useState(0);
  const ctrlRef = useRef<AbortController | null>(null);

  const enrich = useCallback((results: SearchResult[]) => {
    const merge = (m: Map<number, GroupSpecimenSummary>) =>
      setSummaries((prev) => {
        const next = new Map(prev);
        m.forEach((v, k) => next.set(k, v));
        return next;
      });
    const own = new Map<number, GroupSpecimenSummary>();
    for (const r of results) {
      const s = summaryOf(r);
      if (s) own.set(r.group_id, s);
    }
    merge(own);
    // Respaldo para backends sin los campos nuevos: resumen desde Supabase.
    const missing = results.filter((r) => !own.has(r.group_id)).map((r) => r.group_id);
    if (missing.length) getSpecimenSummaries(missing).then(merge);
  }, []);

  useEffect(() => {
    if (q.length < 2) {
      setLoad({ status: "idle" });
      return;
    }
    const ctrl = new AbortController();
    ctrlRef.current = ctrl;
    setLoad({ status: "loading", slow: false });
    const slowTimer = setTimeout(() => setLoad((s) => (s.status === "loading" ? { ...s, slow: true } : s)), SLOW_MS);
    searchGroups({ ...searchParams, offset: 0 }, ctrl.signal)
      .then((data) => {
        setLoad({ status: "ok", query: data.query, mode: data.mode, total: data.total, results: data.results, more: "idle" });
        enrich(data.results);
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setLoad({ status: "error", message: err instanceof ApiError ? err.message : "Error inesperado" });
      })
      .finally(() => clearTimeout(slowTimer));
    return () => {
      ctrl.abort();
      clearTimeout(slowTimer);
    };
    // `serverKey` resume q, modo y filtros de servidor.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverKey, retry]);

  function loadMore() {
    if (load.status !== "ok" || load.more === "loading") return;
    const offset = load.results.length;
    setLoad({ ...load, more: "loading" });
    searchGroups({ ...searchParams, offset }, ctrlRef.current?.signal)
      .then((data) => {
        setLoad((s) =>
          s.status === "ok"
            ? { ...s, total: data.total, results: [...s.results, ...data.results], more: "idle" }
            : s,
        );
        enrich(data.results);
      })
      .catch(() => setLoad((s) => (s.status === "ok" ? { ...s, more: "error" } : s)));
  }

  const updateParams = useCallback(
    (mutate: (p: URLSearchParams) => void) => {
      const next = new URLSearchParams(params.toString());
      mutate(next);
      router.replace(`${pathname}?${next}`, { scroll: false });
    },
    [params, pathname, router],
  );

  const toggle = (name: string, value: string) =>
    updateParams((p) => {
      const values = p.getAll(name);
      p.delete(name);
      (values.includes(value) ? values.filter((v) => v !== value) : [...values, value]).forEach((v) => p.append(name, v));
    });

  const clearFilters = () => updateParams((p) => SERVER_FILTERS.forEach((k) => p.delete(k)));
  const activeFilters =
    universities.length + cities.length + types.length + areas.length + sdgs.length + units.length + (onlyActive ? 1 : 0);

  const loaded = useMemo(() => (load.status === "ok" ? load.results : []), [load]);

  // Opciones de área y ODS: las de lo recolectado, más las ya marcadas (para poder desmarcarlas).
  const areaKey = areas.join("|");
  const sdgKey = sdgs.join("|");
  const areaOptions = useMemo(
    () => withSelected(tally(loaded, summaries, (s) => (s.area ? [s.area] : [])), areaKey ? areaKey.split("|") : []),
    [loaded, summaries, areaKey],
  );
  const sdgOptions = useMemo(
    () => withSelected(tally(loaded, summaries, (s) => s.sdgs.map(String)), sdgKey ? sdgKey.split("|") : []),
    [loaded, summaries, sdgKey],
  );

  // Unidades: las de lo recolectado (si el backend las trae), más las ya marcadas.
  const unitKey = units.join("|");
  const unitOptions = useMemo(() => {
    const m = new Map<string, { label: string; count: number }>();
    for (const r of loaded) {
      if (!r.unit_id || !r.unit_name) continue;
      const k = String(r.unit_id);
      const prev = m.get(k);
      m.set(k, { label: unitLabel(r.unit_name, r.parent_unit_name) ?? r.unit_name, count: (prev?.count ?? 0) + 1 });
    }
    for (const u of unitKey ? unitKey.split("|") : []) if (!m.has(u)) m.set(u, { label: `Unidad ${u}`, count: 0 });
    return [...m.entries()].sort((a, b) => b[1].count - a[1].count || a[1].label.localeCompare(b[1].label, "es"));
  }, [loaded, unitKey]);

  const keep = useMemo(() => {
    const k = new URLSearchParams(params.toString());
    k.delete("q");
    return k;
  }, [params]);
  const from = `${pathname}?${params.toString()}`;

  return (
    <div>
      {/* Cabecera: el buscador es el protagonista */}
      <header className="max-w-3xl pb-8">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Explorar grupos</h1>
        <p className="mt-2 text-[0.9375rem] text-ink-muted">
          Busca entre todos los grupos, institutos y departamentos y filtra por universidad, ciudad, área u ODS.
        </p>
        <div className="mt-5">
          <SearchBox key={q} initialQuery={q} size="lg" keep={keep} autoFocus={!q} />
        </div>
      </header>

      <div className="grid gap-8 border-t border-rule pt-6 lg:grid-cols-12 lg:gap-8">
        {/* Fichero de cajones */}
        <aside aria-labelledby="fichero-titulo" className="lg:col-span-3">
          <div className="lg:sticky lg:top-24">
            <div className="flex items-baseline justify-between gap-3">
              <h2 id="fichero-titulo" className="text-sm font-semibold text-ink">
                Filtros
              </h2>
              {activeFilters > 0 && (
                <button
                  type="button"
                  onClick={clearFilters}
                  className="text-sm text-prussian hover:underline"
                >
                  Quitar filtros ({activeFilters})
                </button>
              )}
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
              <Drawer letter="A" title="Universidad" selected={universities.length} defaultOpen>
                <Options
                  name="university"
                  options={UNIVERSITIES.map((u) => ({ value: u.code, label: u.name, code: u.code }))}
                  selected={universities}
                  onToggle={(v) => toggle("university", v)}
                />
              </Drawer>
              <Drawer letter="B" title="Ciudad" selected={cities.length} defaultOpen>
                <Options
                  name="city"
                  options={CITIES.map((c) => ({ value: c, label: c }))}
                  selected={cities}
                  onToggle={(v) => toggle("city", v)}
                />
              </Drawer>
              <Drawer letter="C" title="Tipo de entidad" selected={types.length} defaultOpen>
                <Options
                  name="type"
                  options={GROUP_TYPE_FILTERS.map((t) => ({ value: t, label: GROUP_TYPE_LABEL[t] }))}
                  selected={types}
                  onToggle={(v) => toggle("type", v)}
                />
              </Drawer>
              <Drawer letter="D" title="Área" selected={areas.length} note={areaOptions.length ? "Según los resultados" : undefined}>
                {areaOptions.length ? (
                  <Options
                    name="area"
                    options={areaOptions.slice(0, 14).map(([a, n]) => ({ value: a, label: a, count: n }))}
                    selected={areas}
                    onToggle={(v) => toggle("area", v)}
                  />
                ) : (
                  <EmptyDrawer />
                )}
              </Drawer>
              <Drawer letter="E" title="ODS" selected={sdgs.length} note={sdgOptions.length ? "Según los resultados" : undefined}>
                {sdgOptions.length ? (
                  <Options
                    name="sdg"
                    options={sdgOptions
                      .sort((a, b) => Number(a[0]) - Number(b[0]))
                      .map(([s, n]) => ({ value: s, label: SDG_LABEL[Number(s)] ?? `ODS ${s}`, code: `ODS ${s.padStart(2, "0")}`, count: n }))}
                    selected={sdgs.map(String)}
                    onToggle={(v) => toggle("sdg", v)}
                  />
                ) : (
                  <EmptyDrawer />
                )}
              </Drawer>
              <Drawer letter="F" title="Unidad" selected={units.length} note={unitOptions.length ? "Según los resultados" : undefined}>
                {unitOptions.length ? (
                  <Options
                    name="unit"
                    options={unitOptions.slice(0, 14).map(([id, u]) => ({ value: id, label: u.label, count: u.count }))}
                    selected={units.map(String)}
                    onToggle={(v) => toggle("unit", v)}
                  />
                ) : (
                  <EmptyDrawer />
                )}
              </Drawer>
              <Drawer letter="G" title="Vigencia" selected={onlyActive ? 1 : 0}>
                <label className="flex cursor-pointer items-start gap-3 py-1.5 text-[0.9375rem] text-ink">
                  <input
                    type="checkbox"
                    checked={onlyActive}
                    onChange={() => updateParams((p) => (onlyActive ? p.delete("active") : p.set("active", "1")))}
                    className="mt-1 size-4 shrink-0 accent-[var(--prussian)]"
                  />
                  <span>
                    Solo con actividad reciente
                    <span className="block text-sm text-ink-muted">Grupos activos en su portal oficial</span>
                  </span>
                </label>
              </Drawer>
              <Drawer letter="H" title="Método de búsqueda" selected={0}>
                <fieldset>
                  <legend className="sr-only">Método de búsqueda</legend>
                  {SEARCH_MODES.map((m) => (
                    <label key={m.value} className="flex cursor-pointer items-start gap-3 py-1.5 text-[0.9375rem] text-ink">
                      <input
                        type="radio"
                        name="mode"
                        value={m.value}
                        checked={mode === m.value}
                        onChange={() => updateParams((p) => (m.value === "hybrid" ? p.delete("mode") : p.set("mode", m.value)))}
                        className="mt-1 size-4 shrink-0 accent-[var(--prussian)]"
                      />
                      <span>
                        {m.label}
                        <span className="block text-sm text-ink-muted">{m.hint}</span>
                      </span>
                    </label>
                  ))}
                </fieldset>
              </Drawer>
            </div>
          </div>
        </aside>

        {/* Resultados */}
        <section aria-labelledby="resultados" className="min-w-0 lg:col-span-9">
          <div aria-live="polite" aria-busy={load.status === "loading"}>
            {load.status === "idle" && <BlankSheet />}

            {load.status === "loading" && (
              <>
                <h2 id="resultados" className="sr-only">
                  Buscando
                </h2>
                {load.slow && (
                  <p role="status" className="mb-4 rounded-xl border border-oxide/30 bg-oxide-wash p-4 text-sm text-ink">
                    El servidor de búsqueda está despertando; la primera consulta puede tardar hasta un minuto.
                  </p>
                )}
                <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
                  {[0, 1, 2].map((i) => (
                    <GerminatingPlate key={i} label={i === 0 ? "Buscando grupos…" : ""} />
                  ))}
                </div>
              </>
            )}

            {load.status === "error" && (
              <div role="alert" className="rounded-xl border border-oxide/30 bg-oxide-wash p-5">
                <h2 id="resultados" className="font-semibold text-ink">
                  La búsqueda no responde
                </h2>
                <p className="mt-2 max-w-[60ch] text-ink-muted">{load.message}</p>
                <Button variant="ink" size="sm" className="mt-4" onClick={() => setRetry((n) => n + 1)}>
                  Reintentar
                </Button>
              </div>
            )}

            {load.status === "ok" && load.total === 0 && (
              <NoSpecimens query={load.query} hasFilters={activeFilters > 0} onClear={clearFilters} />
            )}

            {load.status === "ok" && load.total > 0 && (
              <>
                <div className="flex flex-wrap items-end justify-between gap-4 border-b border-rule pb-4">
                  <div>
                    <h2 id="resultados" className="text-lg font-semibold text-ink">
                      <span className="tabular">{load.total.toLocaleString("es-ES")}</span>{" "}
                      {load.total === 1 ? "grupo" : "grupos"} para «{load.query}»
                    </h2>
                    <p className="mt-1 text-sm text-ink-subtle">
                      Por relevancia · {SEARCH_MODES.find((m) => m.value === load.mode)?.label.toLowerCase()} ·{" "}
                      {loaded.length} cargados
                    </p>
                  </div>
                  <ViewToggle
                    view={view}
                    onChange={(v) => updateParams((p) => (v === "list" ? p.set("vista", "lista") : p.delete("vista")))}
                  />
                </div>

                {view === "grid" ? (
                  <Reveal as="ol" className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                    {loaded.map((r, i) => (
                      <RevealItem as="li" key={r.group_id}>
                        <SpecimenCard result={r} summary={summaries.get(r.group_id)} index={i + 1} from={from} />
                      </RevealItem>
                    ))}
                  </Reveal>
                ) : (
                  <SpecimenList results={loaded} summaries={summaries} from={from} />
                )}

                <div className="mt-12 flex flex-col items-center gap-3 border-t border-rule pt-8 text-center">
                  <p className="text-sm text-ink-subtle">
                    {loaded.length} de {load.total} grupos
                  </p>
                  {loaded.length < load.total && (
                    <Button variant="ink" onClick={loadMore} disabled={load.more === "loading"}>
                      {load.more === "loading" ? "Cargando…" : `Cargar ${Math.min(BATCH, load.total - loaded.length)} más`}
                    </Button>
                  )}
                  {load.more === "error" && (
                    <p role="alert" className="text-sm text-oxide">
                      No se han podido cargar más. Vuelve a intentarlo.
                    </p>
                  )}
                </div>
              </>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

function tally(
  results: SearchResult[],
  summaries: Map<number, GroupSpecimenSummary>,
  pick: (s: GroupSpecimenSummary) => string[],
): [string, number][] {
  const m = new Map<string, number>();
  for (const r of results) {
    const s = summaries.get(r.group_id);
    if (s) for (const k of pick(s)) m.set(k, (m.get(k) ?? 0) + 1);
  }
  return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "es"));
}

function withSelected(options: [string, number][], selected: string[]): [string, number][] {
  const have = new Set(options.map(([k]) => k));
  return [...options, ...selected.filter((x) => !have.has(x)).map((x) => [x, 0] as [string, number])];
}

/* ---------- Filtros ---------- */

function Drawer({
  letter,
  title,
  selected,
  note,
  defaultOpen,
  children,
}: {
  letter: string;
  title: string;
  selected: number;
  note?: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details open={defaultOpen || selected > 0} className="group/drawer rounded-xl border border-rule bg-paper" data-letter={letter}>
      <summary className="flex cursor-pointer list-none items-center gap-3 px-3 py-2.5 [&::-webkit-details-marker]:hidden">
        <span className="flex-1 text-sm font-medium text-ink">{title}</span>
        {selected > 0 && (
          <span className="tabular rounded-full bg-prussian-wash px-1.5 text-xs leading-5 text-prussian-ink">
            {selected}
            <span className="sr-only"> seleccionados</span>
          </span>
        )}
        <ChevronDown aria-hidden className="size-4 text-ink-subtle transition-transform duration-200 group-open/drawer:rotate-180" />
      </summary>
      <div className="border-t border-rule px-3 pb-3 pt-2">
        {note && <p className="pb-1 text-xs text-ink-subtle">{note}</p>}
        {children}
      </div>
    </details>
  );
}

function Options({
  name,
  options,
  selected,
  onToggle,
}: {
  name: string;
  options: { value: string; label: string; code?: string; count?: number }[];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  return (
    <ul className="divide-y divide-rule/60">
      {options.map((o) => (
        <li key={o.value}>
          <label className="flex cursor-pointer items-start gap-2.5 py-1.5 text-sm leading-snug text-ink hover:text-prussian-ink">
            <input
              type="checkbox"
              name={name}
              value={o.value}
              checked={selected.includes(o.value)}
              onChange={() => onToggle(o.value)}
              className="mt-0.5 size-4 shrink-0 accent-[var(--prussian)]"
            />
            <span className="min-w-0 flex-1">
              
              {o.label}
            </span>
            {o.count !== undefined && <span className="tabular text-xs text-ink-subtle">{o.count}</span>}
          </label>
        </li>
      ))}
    </ul>
  );
}

function EmptyDrawer() {
  return <p className="py-1.5 text-sm text-ink-subtle">Aparece al buscar.</p>;
}

function ViewToggle({ view, onChange }: { view: "grid" | "list"; onChange: (v: "grid" | "list") => void }) {
  const btn = (v: "grid" | "list", label: string, icon: ReactNode) => (
    <button
      type="button"
      aria-pressed={view === v}
      onClick={() => onChange(v)}
      className={cn(
        "inline-flex h-8 items-center gap-2 rounded-md px-3 text-sm transition-colors duration-200",
        view === v ? "bg-paper text-ink shadow-[var(--shadow-card)]" : "text-ink-subtle hover:text-ink",
      )}
    >
      {icon}
      {label}
    </button>
  );
  return (
    <div role="group" aria-label="Vista de resultados" className="inline-flex rounded-lg bg-paper-deep p-1">
      {btn(
        "grid",
        "Tarjetas",
        <svg aria-hidden viewBox="0 0 14 14" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="1.2">
          <rect x="1" y="1" width="5" height="5" />
          <rect x="8" y="1" width="5" height="5" />
          <rect x="1" y="8" width="5" height="5" />
          <rect x="8" y="8" width="5" height="5" />
        </svg>,
      )}
      {btn(
        "list",
        "Lista",
        <svg aria-hidden viewBox="0 0 14 14" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="1.2">
          <path d="M1 2.5h12M1 7h12M1 11.5h12" />
        </svg>,
      )}
    </div>
  );
}

/* ---------- Resultados ---------- */

function groupHref(id: number, from: string) {
  return `/grupos/${id}?${new URLSearchParams({ volver: from })}`;
}

/** SCRUM-136: palabras clave de las líneas que casan con la consulta (sin repetir, máx. 4). */
function matchedKeywords(r: SearchResult): string[] {
  return [...new Set(r.matched_lines.flatMap((l) => l.keywords ?? []))].slice(0, 4);
}


function SpecimenCard({
  result: r,
  summary: s,
  from,
}: {
  result: SearchResult;
  summary?: GroupSpecimenSummary;
  index?: number;
  from: string;
}) {
  const href = groupHref(r.group_id, from);
  return (
    <Plate interactive className="flex h-full flex-col p-4! sm:p-4!">
      <div className="flex items-start gap-3">
        <UniversityLogo code={r.university_code} name={r.university_name} size="sm" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs text-ink-subtle">
            {r.university_name} · {GROUP_TYPE_LABEL[r.group_type] ?? r.group_type}
          </p>
          <h3 className="mt-0.5 leading-snug font-semibold text-ink">
            <Link href={href} className="after:absolute after:inset-0 after:content-[''] hover:text-prussian focus-visible:outline-none">
              {r.group_name}
              {r.acronym && <span className="font-normal text-ink-subtle"> · {r.acronym}</span>}
            </Link>
          </h3>
        </div>
      </div>
      {r.unit_name && <p className="mt-2 line-clamp-1 text-sm text-ink-subtle">{unitLabel(r.unit_name, r.parent_unit_name)}</p>}
      {r.matched_lines.length > 0 && (
        <p className="mt-3 line-clamp-2 text-sm text-ink">
          <span className="text-ink-subtle">Encaja en: </span>
          {r.matched_lines.map((l) => l.name).join(" · ")}
        </p>
      )}
      {matchedKeywords(r).length > 0 && (
        <p className="mt-1 line-clamp-1 text-sm text-ink-muted">
          <span className="text-ink-subtle">Palabras clave: </span>
          {matchedKeywords(r).join(" · ")}
        </p>
      )}
      <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3">
        {s && (
          <span className="tabular text-xs text-ink-subtle">
            {s.lines} líneas · {s.researchers} investigadores{s.publications ? ` · ${s.publications} publicaciones` : ""}
          </span>
        )}
        <span className="flex-1" />
        {s?.sdg && <Tag tone="prussian">ODS {s.sdg}</Tag>}
        {s && !s.active && <Tag>Sin actividad reciente</Tag>}
      </div>
    </Plate>
  );
}

function SpecimenList({
  results,
  summaries,
  from,
}: {
  results: SearchResult[];
  summaries: Map<number, GroupSpecimenSummary>;
  from: string;
}) {
  return (
    <ol className="mt-4 overflow-hidden rounded-xl border border-rule [&>li:last-child]:border-b-0">
      {results.map((r) => {
        const s = summaries.get(r.group_id);
        return (
          <li
            key={r.group_id}
            className="group/row relative grid grid-cols-[2rem_1fr] gap-x-3 gap-y-1 border-b border-rule px-2 py-3 transition-colors duration-200 hover:bg-paper-deep sm:grid-cols-[2rem_1fr_auto] sm:items-center"
          >
            <UniversityLogo code={r.university_code} name={r.university_name} size="sm" />
            <div className="min-w-0">
              <Link
                href={groupHref(r.group_id, from)}
                className="font-medium leading-snug text-ink after:absolute after:inset-0 after:content-[''] group-hover/row:text-prussian"
              >
                {r.group_name}
                {r.acronym && <span className="font-normal text-ink-subtle"> · {r.acronym}</span>}
              </Link>
              <p className="text-sm text-ink-muted">
                {r.university_code} · {GROUP_TYPE_LABEL[r.group_type] ?? r.group_type}
                {s?.area ? ` · ${s.area}` : ""}
                {r.unit_name ? ` · ${unitLabel(r.unit_name, r.parent_unit_name)}` : ""}
              </p>
              {r.matched_lines.length > 0 && (
                <p className="mt-1 line-clamp-1 text-sm text-ink">{r.matched_lines.map((l) => l.name).join(" · ")}</p>
              )}
            </div>
            <span className="col-start-2 flex gap-2 sm:col-start-auto">
              {s?.sdg && <Tag tone="prussian">ODS {s.sdg}</Tag>}
              {s && !s.active && <Tag>Sin actividad reciente</Tag>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/* ---------- Estados vacíos ---------- */

function BlankSheet() {
  return (
    <div className="rounded-xl border border-dashed border-rule-strong p-6 sm:p-8">
      <h2 id="resultados" className="text-lg font-semibold text-ink">
        Escribe un tema para ver los grupos que lo investigan
      </h2>
      <p className="mt-2 max-w-[60ch] text-sm text-ink-muted">
        Grupos, institutos y departamentos de 10 universidades españolas, cada uno con su fuente oficial.
      </p>
      <Suggestions />
    </div>
  );
}

function NoSpecimens({ query, hasFilters, onClear }: { query: string; hasFilters: boolean; onClear: () => void }) {
  return (
    <div className="rounded-xl border border-dashed border-rule-strong p-6 sm:p-8">
      <h2 id="resultados" className="text-lg font-semibold text-ink">
        No hay grupos para «{query}»
      </h2>
      <p className="mt-2 max-w-[60ch] text-sm text-ink-muted">
        Prueba con un término más general, un sinónimo o en otro idioma{hasFilters ? ", o quita los filtros" : ""}.
      </p>
      {hasFilters && (
        <Button variant="ink" size="sm" className="mt-4" onClick={onClear}>
          Quitar filtros
        </Button>
      )}
      <Suggestions />
    </div>
  );
}

function Suggestions() {
  return (
    <div className="mt-5 flex flex-wrap items-center gap-2">
      <span className="mr-1 text-sm text-ink-subtle">Prueba con</span>
      {EXAMPLE_QUERIES.map((s) => (
        <Link
          key={s}
          href={`/explorar?${new URLSearchParams({ q: s })}`}
          className="rounded-full border border-rule px-3 py-1 text-sm text-ink-muted transition-colors hover:border-rule-strong hover:text-ink"
        >
          {s}
        </Link>
      ))}
    </div>
  );
}
