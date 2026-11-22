"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Button, catalogCode, cn, GerminatingPlate, Plate, Reveal, RevealItem, Specimen, Tag } from "@/components/ui";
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
      <header className="grid gap-8 pb-12 lg:grid-cols-12 lg:gap-6 lg:pb-16">
        <div className="flex items-baseline gap-4 lg:col-span-3 lg:flex-col lg:gap-2">
          <span className="tabular font-mono text-sm text-ink">Colección</span>
          <h1 className="folio text-ink-subtle">Explorador del herbario</h1>
        </div>
        <div className="lg:col-span-9">
          <SearchBox key={q} initialQuery={q} size="lg" keep={keep} autoFocus={!q} />
        </div>
      </header>

      <div className="grid gap-10 border-t border-ink pt-6 lg:grid-cols-12 lg:gap-6">
        {/* Fichero de cajones */}
        <aside aria-labelledby="fichero-titulo" className="lg:col-span-3">
          <div className="lg:sticky lg:top-24">
            <div className="flex items-baseline justify-between gap-3">
              <h2 id="fichero-titulo" className="folio text-ink">
                Fichero
              </h2>
              {activeFilters > 0 && (
                <button
                  type="button"
                  onClick={clearFilters}
                  className="folio text-chlorophyll underline decoration-1 underline-offset-4 hover:text-chlorophyll-ink"
                >
                  Vaciar cajones ({activeFilters})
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
              <Drawer letter="D" title="Área" selected={areas.length} note={areaOptions.length ? "opciones de lo recolectado" : undefined}>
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
              <Drawer letter="E" title="ODS" selected={sdgs.length} note={sdgOptions.length ? "opciones de lo recolectado" : undefined}>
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
              <Drawer letter="F" title="Unidad" selected={units.length} note={unitOptions.length ? "opciones de lo recolectado" : undefined}>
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
                    className="mt-1 size-4 shrink-0 accent-[var(--chlorophyll)]"
                  />
                  <span>
                    Solo en flor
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
                        className="mt-1 size-4 shrink-0 accent-[var(--chlorophyll)]"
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
                  <p role="status" className="mb-4 border border-oxide bg-oxide-wash p-4 text-[0.9375rem] text-ink">
                    El servidor de búsqueda está despertando; la primera consulta puede tardar hasta un minuto.
                  </p>
                )}
                <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
                  {[0, 1, 2].map((i) => (
                    <GerminatingPlate key={i} label={i === 0 ? "Recolectando especímenes…" : ""} />
                  ))}
                </div>
              </>
            )}

            {load.status === "error" && (
              <div role="alert" className="border border-oxide bg-oxide-wash p-6">
                <h2 id="resultados" className="font-display text-2xl font-light text-ink">
                  La colección no responde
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
                    <h2 id="resultados" className="font-display text-2xl font-light tracking-tight text-ink sm:text-3xl">
                      <span className="tabular font-mono text-[0.8em]">{load.total.toLocaleString("es-ES")}</span>{" "}
                      {load.total === 1 ? "espécimen" : "especímenes"} para <em>«{load.query}»</em>
                    </h2>
                    <p className="folio mt-2 text-ink-subtle">
                      Por relevancia · {SEARCH_MODES.find((m) => m.value === load.mode)?.label.toLowerCase()} ·{" "}
                      {loaded.length} recolectados
                    </p>
                  </div>
                  <ViewToggle
                    view={view}
                    onChange={(v) => updateParams((p) => (v === "list" ? p.set("vista", "lista") : p.delete("vista")))}
                  />
                </div>

                {view === "grid" ? (
                  <Reveal as="ol" className="mt-8 grid gap-x-6 gap-y-10 sm:grid-cols-2 xl:grid-cols-3">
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
                  <p className="folio text-ink-subtle">
                    {loaded.length} de {load.total} pliegos recolectados
                  </p>
                  {loaded.length < load.total && (
                    <Button variant="ink" onClick={loadMore} disabled={load.more === "loading"}>
                      {load.more === "loading" ? "Recolectando…" : `Cargar ${Math.min(BATCH, load.total - loaded.length)} más`}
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

/* ---------- Fichero ---------- */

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
    <details open={defaultOpen || selected > 0} className="group/drawer border border-rule bg-paper-deep open:border-ink">
      <summary className="flex cursor-pointer list-none items-center gap-3 px-3 py-3 [&::-webkit-details-marker]:hidden">
        {/* Portaetiquetas del cajón */}
        <span aria-hidden className="grid h-7 w-7 shrink-0 place-items-center border border-ink font-mono text-xs text-ink">
          {letter}
        </span>
        <span className="flex-1 text-[0.9375rem] font-medium text-ink">{title}</span>
        {selected > 0 && (
          <span className="tabular bg-chlorophyll-wash px-1.5 font-mono text-xs leading-5 text-chlorophyll-ink">
            {selected}
            <span className="sr-only"> seleccionados</span>
          </span>
        )}
        {/* Tirador */}
        <span
          aria-hidden
          className="h-2 w-5 rounded-b-sm border border-t-0 border-ink-subtle transition-transform duration-200 group-open/drawer:translate-y-0.5"
        />
      </summary>
      <div className="border-t border-dashed border-rule px-3 pb-3 pt-2">
        {note && <p className="folio pb-1 text-ink-subtle">{note}</p>}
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
          <label className="flex cursor-pointer items-start gap-3 py-1.5 text-[0.9375rem] leading-snug text-ink hover:text-chlorophyll-ink">
            <input
              type="checkbox"
              name={name}
              value={o.value}
              checked={selected.includes(o.value)}
              onChange={() => onToggle(o.value)}
              className="mt-0.5 size-4 shrink-0 accent-[var(--chlorophyll)]"
            />
            <span className="min-w-0 flex-1">
              {o.code && <span className="tabular mr-2 font-mono text-xs text-ink-subtle">{o.code}</span>}
              {o.label}
            </span>
            {o.count !== undefined && <span className="tabular font-mono text-xs text-ink-subtle">{o.count}</span>}
          </label>
        </li>
      ))}
    </ul>
  );
}

function EmptyDrawer() {
  return <p className="py-1.5 text-sm italic text-ink-muted">Se rellena al recolectar especímenes.</p>;
}

function ViewToggle({ view, onChange }: { view: "grid" | "list"; onChange: (v: "grid" | "list") => void }) {
  const btn = (v: "grid" | "list", label: string, icon: ReactNode) => (
    <button
      type="button"
      aria-pressed={view === v}
      onClick={() => onChange(v)}
      className={cn(
        "inline-flex h-9 items-center gap-2 px-3 text-sm transition-colors duration-200",
        view === v ? "bg-ink text-paper" : "text-ink-muted hover:text-ink",
      )}
    >
      {icon}
      {label}
    </button>
  );
  return (
    <div role="group" aria-label="Vista de resultados" className="inline-flex border border-ink">
      {btn(
        "grid",
        "Pliegos",
        <svg aria-hidden viewBox="0 0 14 14" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="1.2">
          <rect x="1" y="1" width="5" height="5" />
          <rect x="8" y="1" width="5" height="5" />
          <rect x="1" y="8" width="5" height="5" />
          <rect x="8" y="8" width="5" height="5" />
        </svg>,
      )}
      {btn(
        "list",
        "Índice",
        <svg aria-hidden viewBox="0 0 14 14" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="1.2">
          <path d="M1 2.5h12M1 7h12M1 11.5h12" />
        </svg>,
      )}
    </div>
  );
}

/* ---------- Especímenes ---------- */

function groupHref(id: number, from: string) {
  return `/grupos/${id}?${new URLSearchParams({ volver: from })}`;
}

/** SCRUM-136: palabras clave de las líneas que casan con la consulta (sin repetir, máx. 4). */
function matchedKeywords(r: SearchResult): string[] {
  return [...new Set(r.matched_lines.flatMap((l) => l.keywords ?? []))].slice(0, 4);
}

function codeOf(r: SearchResult, s?: GroupSpecimenSummary) {
  return catalogCode(r.university_code, s?.area ?? GROUP_TYPE_LABEL[r.group_type] ?? "XX", r.group_id);
}

function SpecimenCard({
  result: r,
  summary: s,
  index,
  from,
}: {
  result: SearchResult;
  summary?: GroupSpecimenSummary;
  index: number;
  from: string;
}) {
  const href = groupHref(r.group_id, from);
  const data = {
    id: r.group_id,
    lines: s?.lines ?? Math.max(r.matched_lines.length, 3),
    researchers: s?.researchers ?? 4,
    publications: s?.publications ?? 0,
    sdg: s?.sdg ?? null,
    active: s?.active ?? true,
  };
  return (
    <Plate interactive className="flex h-full flex-col p-0! sm:p-0!">
      <div className="relative px-6 pt-6">
        <span className="folio absolute left-4 top-3 text-ink-subtle">Pl. {String(index).padStart(2, "0")}</span>
        {s && !s.active && (
          <Tag className="absolute right-3 top-3" tone="outline">
            En reposo
          </Tag>
        )}
        <Specimen data={data} className="mx-auto max-w-[11rem]" />
      </div>
      {/* Etiqueta de herbario compacta */}
      <div className="mx-4 -mt-2 mb-4 flex flex-1 flex-col border border-ink bg-paper p-3 shadow-[3px_3px_0_0_var(--paper-edge)]">
        <div className="flex items-baseline justify-between gap-3 border-b border-ink pb-1.5">
          <span className="folio">{GROUP_TYPE_LABEL[r.group_type] ?? r.group_type}</span>
          <span className="tabular font-mono text-[0.6875rem] tracking-wide text-ink">{codeOf(r, s)}</span>
        </div>
        <h3 className="mt-2 font-display text-lg leading-snug italic text-ink [font-variation-settings:'opsz'_36]">
          <Link
            href={href}
            className="after:absolute after:inset-0 after:content-[''] hover:text-chlorophyll-ink focus-visible:outline-none"
          >
            {r.group_name}
            {r.acronym && <span className="not-italic text-ink-muted"> · {r.acronym}</span>}
          </Link>
        </h3>
        <p className="mt-1 text-sm text-ink-muted">{r.university_name}</p>
        {r.unit_name && (
          <p className="mt-0.5 line-clamp-2 text-sm text-ink-muted">{unitLabel(r.unit_name, r.parent_unit_name)}</p>
        )}
        {r.matched_lines.length > 0 && (
          <p className="mt-3 line-clamp-2 border-t border-dashed border-rule pt-2 text-sm text-ink">
            <span className="folio mr-1.5 text-ink-subtle">Encaja en</span>
            {r.matched_lines.map((l) => l.name).join(" · ")}
          </p>
        )}
        {matchedKeywords(r).length > 0 && (
          <p className="mt-1 line-clamp-1 text-sm text-ink-muted">
            <span className="folio mr-1.5 text-ink-subtle">Palabra clave</span>
            {matchedKeywords(r).join(" · ")}
          </p>
        )}
        {s?.sdg && (
          <p className="mt-auto pt-3">
            <Tag tone="chlorophyll">ODS {s.sdg}</Tag>
          </p>
        )}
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
    <ol className="mt-4">
      {results.map((r, i) => {
        const s = summaries.get(r.group_id);
        return (
          <li
            key={r.group_id}
            className="group/row relative grid grid-cols-[2.5rem_1fr] gap-x-4 gap-y-1 border-b border-rule py-4 transition-colors duration-200 hover:bg-paper-deep sm:grid-cols-[2.5rem_10rem_1fr_auto] sm:items-baseline"
          >
            <span className="tabular font-mono text-xs text-ink-subtle">{String(i + 1).padStart(3, "0")}</span>
            <span className="tabular hidden font-mono text-xs text-ink sm:block">{codeOf(r, s)}</span>
            <div className="min-w-0">
              <Link
                href={groupHref(r.group_id, from)}
                className="font-display text-lg leading-snug italic text-ink after:absolute after:inset-0 after:content-[''] group-hover/row:text-chlorophyll-ink"
              >
                {r.group_name}
                {r.acronym && <span className="not-italic text-ink-muted"> · {r.acronym}</span>}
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
              {s?.sdg && <Tag tone="chlorophyll">ODS {s.sdg}</Tag>}
              {s && !s.active && <Tag>En reposo</Tag>}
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
    <div className="grid items-center gap-10 border border-dashed border-rule p-6 sm:p-10 md:grid-cols-[14rem_1fr]">
      <svg aria-hidden viewBox="0 0 160 220" className="mx-auto w-40 text-ink-subtle" fill="none" stroke="currentColor">
        <rect x="8" y="6" width="144" height="208" strokeWidth="0.8" />
        <path d="M40 168H120" strokeWidth="0.8" strokeDasharray="1 4" />
        <rect x="58" y="40" width="22" height="7" transform="rotate(-8 69 43)" className="fill-paper-edge" stroke="none" />
        <rect x="84" y="150" width="22" height="7" transform="rotate(6 95 153)" className="fill-paper-edge" stroke="none" />
        <rect x="96" y="182" width="48" height="24" strokeWidth="0.8" />
        <path d="M100 190h30M100 198h20" strokeWidth="0.6" />
      </svg>
      <div>
        <p className="folio text-ink-subtle">Pliego en blanco</p>
        <h2 id="resultados" className="mt-2 max-w-[20ch] font-display text-3xl font-light tracking-tight text-ink sm:text-4xl">
          Escribe un tema y recolectaremos los <em className="text-chlorophyll">especímenes</em> que lo estudian.
        </h2>
        <p className="mt-4 max-w-[56ch] text-ink-muted">
          Grupos, institutos y departamentos de la UPV, la UV y la UC3M, cada uno con su fuente oficial.
        </p>
        <Suggestions />
      </div>
    </div>
  );
}

function NoSpecimens({ query, hasFilters, onClear }: { query: string; hasFilters: boolean; onClear: () => void }) {
  return (
    <div className="border border-dashed border-rule p-6 sm:p-10">
      <p className="folio text-ink-subtle">Expedición sin hallazgos</p>
      <h2 id="resultados" className="mt-2 max-w-[24ch] font-display text-3xl font-light tracking-tight text-ink sm:text-4xl">
        Nadie en la colección investiga <em>«{query}»</em>… todavía.
      </h2>
      <p className="mt-4 max-w-[56ch] text-ink-muted">
        Prueba con un término más general, con un sinónimo o en otro idioma
        {hasFilters ? ", o vacía los cajones del fichero" : ""}.
      </p>
      {hasFilters && (
        <Button variant="ink" size="sm" className="mt-5" onClick={onClear}>
          Vaciar cajones
        </Button>
      )}
      <Suggestions />
    </div>
  );
}

function Suggestions() {
  return (
    <div className="mt-6 flex flex-wrap items-baseline gap-x-1 gap-y-2">
      <span className="folio mr-2 text-ink-subtle">Prueba con</span>
      {EXAMPLE_QUERIES.map((s, i) => (
        <span key={s}>
          <Link
            href={`/explorar?${new URLSearchParams({ q: s })}`}
            className="text-[0.9375rem] text-ink-muted underline decoration-rule underline-offset-4 transition-colors hover:text-ink hover:decoration-chlorophyll"
          >
            {s}
          </Link>
          {i < EXAMPLE_QUERIES.length - 1 && <span className="text-ink-subtle">,&nbsp;</span>}
        </span>
      ))}
    </div>
  );
}
