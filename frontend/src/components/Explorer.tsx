"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, type SearchMode, type SearchResponse, searchGroups } from "@/lib/api";
import { CITIES, GROUP_TYPE_FILTERS, GROUP_TYPE_LABEL, SEARCH_MODES, UNIVERSITIES } from "@/lib/labels";
import { ResultCard } from "./ResultCard";
import { SearchBox } from "./SearchBox";
import { EmptyState, ErrorState, ResultSkeleton } from "./States";

const PAGE_SIZE = 10;
/** Pasado este tiempo se avisa de que el backend puede estar arrancando (plan gratuito de Render, R-11). */
const SLOW_MS = 4000;

type State =
  | { status: "idle" }
  | { status: "loading"; slow: boolean }
  | { status: "error"; message: string }
  | { status: "ok"; data: SearchResponse };

export function Explorer() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  const q = (params.get("q") ?? "").trim();
  const universities = params.getAll("university");
  const cities = params.getAll("city");
  const types = params.getAll("type");
  const modeParam = params.get("mode");
  const mode: SearchMode = SEARCH_MODES.some((m) => m.value === modeParam) ? (modeParam as SearchMode) : "hybrid";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const key = params.toString();

  const [state, setState] = useState<State>({ status: "idle" });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (q.length < 2) {
      setState({ status: "idle" });
      return;
    }
    const ctrl = new AbortController();
    setState({ status: "loading", slow: false });
    const slowTimer = setTimeout(() => setState((s) => (s.status === "loading" ? { ...s, slow: true } : s)), SLOW_MS);
    searchGroups(
      {
        q,
        university: universities,
        city: cities,
        groupType: types,
        mode,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      },
      ctrl.signal,
    )
      .then((data) => setState({ status: "ok", data }))
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setState({ status: "error", message: err instanceof ApiError ? err.message : "Error inesperado" });
      })
      .finally(() => clearTimeout(slowTimer));
    return () => {
      ctrl.abort();
      clearTimeout(slowTimer);
    };
    // `key` resume todos los parámetros de la URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, retry]);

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
      (values.includes(value) ? values.filter((v) => v !== value) : [...values, value]).forEach((v) =>
        p.append(name, v),
      );
      p.delete("page");
    });

  const clearFilters = () =>
    updateParams((p) => {
      ["university", "city", "type", "page"].forEach((k) => p.delete(k));
    });

  const goToPage = (n: number) => {
    updateParams((p) => (n <= 1 ? p.delete("page") : p.set("page", String(n))));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const activeFilters = universities.length + cities.length + types.length;

  return (
    <div className="grid gap-6 lg:grid-cols-[16rem_1fr] lg:gap-8">
      <div className="lg:col-start-2">
        <SearchBox key={q} initialQuery={q} size="md" />
      </div>
      <aside aria-label="Filtros" className="lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <div className="space-y-4 rounded-xl border border-line p-4 lg:sticky lg:top-20 lg:space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-ink">Filtros</h2>
            {activeFilters > 0 && (
              <button type="button" onClick={clearFilters} className="text-sm text-brand hover:underline">
                Quitar ({activeFilters})
              </button>
            )}
          </div>
          <fieldset>
            <legend className="text-sm font-medium text-ink">Tipo de búsqueda</legend>
            <div className="mt-2 flex flex-wrap gap-1.5 lg:flex-col">
              {SEARCH_MODES.map((m) => (
                <label
                  key={m.value}
                  title={m.hint}
                  className={`cursor-pointer rounded-md border px-2.5 py-1.5 text-sm ${
                    mode === m.value ? "border-brand bg-brand-soft text-brand-strong" : "border-line text-muted"
                  }`}
                >
                  <input
                    type="radio"
                    name="mode"
                    value={m.value}
                    checked={mode === m.value}
                    onChange={() =>
                      updateParams((p) => {
                        if (m.value === "hybrid") p.delete("mode");
                        else p.set("mode", m.value);
                        p.delete("page");
                      })
                    }
                    className="sr-only"
                  />
                  {m.label}
                </label>
              ))}
            </div>
          </fieldset>
          <FilterGroup
            legend="Universidad"
            options={UNIVERSITIES.map((u) => ({ value: u.code, label: u.code, title: u.name }))}
            selected={universities}
            onToggle={(v) => toggle("university", v)}
          />
          <FilterGroup
            legend="Ciudad"
            options={CITIES.map((c) => ({ value: c, label: c }))}
            selected={cities}
            onToggle={(v) => toggle("city", v)}
          />
          <FilterGroup
            legend="Tipo de resultado"
            options={GROUP_TYPE_FILTERS.map((t) => ({ value: t, label: GROUP_TYPE_LABEL[t] }))}
            selected={types}
            onToggle={(v) => toggle("type", v)}
          />
        </div>
      </aside>

      <section aria-labelledby="resultados" className="min-w-0 lg:col-start-2">
        <div aria-live="polite">
          {state.status === "idle" && (
            <EmptyState title="Escribe qué te gustaría investigar">
              Busca por tema, técnica o área; por ejemplo «visión por computador» o «recursos hídricos».
            </EmptyState>
          )}
          {state.status === "loading" && (
            <>
              {state.slow && (
                <p role="status" className="mb-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
                  El servidor de búsqueda está arrancando; la primera consulta puede tardar hasta un minuto.
                </p>
              )}
              <ResultSkeleton />
            </>
          )}
          {state.status === "error" && (
            <ErrorState
              title="No se han podido cargar los resultados"
              message={state.message}
              onRetry={() => setRetry((n) => n + 1)}
            />
          )}
          {state.status === "ok" && (
            <Results
              data={state.data}
              from={`${pathname}?${key}`}
              page={page}
              onPage={goToPage}
              hasFilters={activeFilters > 0}
              onClear={clearFilters}
            />
          )}
        </div>
      </section>
    </div>
  );
}

function Results({
  data,
  from,
  page,
  onPage,
  hasFilters,
  onClear,
}: {
  data: SearchResponse;
  from: string;
  page: number;
  onPage: (n: number) => void;
  hasFilters: boolean;
  onClear: () => void;
}) {
  if (data.total === 0) {
    return (
      <EmptyState title={`No hay resultados para «${data.query}»`}>
        <p>Prueba con otras palabras o con un término más general.</p>
        {hasFilters && (
          <button type="button" onClick={onClear} className="mt-2 font-medium text-brand hover:underline">
            Quitar los filtros
          </button>
        )}
      </EmptyState>
    );
  }
  const pages = Math.ceil(data.total / data.limit);
  const first = data.offset + 1;
  const last = data.offset + data.results.length;
  return (
    <>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h1 id="resultados" className="text-lg font-semibold text-ink">
          {data.total} {data.total === 1 ? "resultado" : "resultados"} para «{data.query}»
        </h1>
        <p className="text-sm text-subtle">
          Ordenados por relevancia ({SEARCH_MODES.find((m) => m.value === data.mode)?.label.toLowerCase()}) · {first}–
          {last}
        </p>
      </div>
      <ol className="space-y-3">
        {data.results.map((r) => (
          <li key={r.group_id}>
            <ResultCard result={r} from={from} />
          </li>
        ))}
      </ol>
      {pages > 1 && (
        <nav aria-label="Paginación" className="mt-6 flex items-center justify-between gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
            className="rounded-md border border-line px-3 py-2 text-sm disabled:opacity-40"
          >
            ← Anterior
          </button>
          <span className="text-sm text-subtle">
            Página {page} de {pages}
          </span>
          <button
            type="button"
            disabled={page >= pages}
            onClick={() => onPage(page + 1)}
            className="rounded-md border border-line px-3 py-2 text-sm disabled:opacity-40"
          >
            Siguiente →
          </button>
        </nav>
      )}
    </>
  );
}

function FilterGroup({
  legend,
  options,
  selected,
  onToggle,
}: {
  legend: string;
  options: { value: string; label: string; title?: string }[];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-2 lg:flex-col lg:gap-1.5">
        {options.map((o) => (
          <label
            key={o.value}
            title={o.title}
            className="flex cursor-pointer items-center gap-2 rounded-md px-1 py-0.5 text-sm text-ink hover:bg-surface"
          >
            <input
              type="checkbox"
              checked={selected.includes(o.value)}
              onChange={() => onToggle(o.value)}
              className="size-4 accent-brand"
            />
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
