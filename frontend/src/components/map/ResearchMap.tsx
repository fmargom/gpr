"use client";

import "leaflet/dist/leaflet.css";
import { ChevronRight, ExternalLink, Search, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { cn, Skeleton } from "@/components/ui";
import { UniversityLogo } from "@/components/UniversityLogo";
import { OPPORTUNITY_TYPE_LABEL } from "@/lib/labels";
import { getSupabase } from "@/lib/supabase";

// SCRUM-143: mapa de la investigación. Buscas un área o tema y ves en qué universidades hay grupos u
// oportunidades que encajan, con el detalle al pulsar. Lecturas directas a Supabase (clave pública + RLS).

type Uni = { id: number; code: string; name: string; city: string; lat: number; lng: number };
type Group = { id: number; name: string; acronym: string | null; area: string | null; university_id: number };
type Opp = {
  id: number;
  title: string;
  type: string;
  deadline: string | null;
  url: string;
  universityIds: number[];
};
type Layer = "groups" | "opportunities";

const TOPICS = [
  "Inteligencia artificial",
  "Robótica",
  "Energía",
  "Agua",
  "Cambio climático",
  "Salud",
  "Cáncer",
  "Materiales",
  "Agricultura",
  "Economía",
  "Educación",
  "Patrimonio",
];

const dateFmt = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric" });

/** Patrón ilike que ignora tildes: cada vocal (con o sin tilde) pasa a comodín de un carácter. */
function pattern(q: string): string | null {
  const clean = q
    .normalize("NFC")
    .replace(/[^\p{L}\p{N} ]/gu, " ")
    .trim()
    .replace(/\s+/g, " ");
  if (clean.length < 2) return null;
  return `*${clean.replace(/[aeiouáéíóúüAEIOUÁÉÍÓÚÜ]/g, "_")}*`;
}

const norm = (s: string) =>
  s
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

/** Supabase devuelve como mucho 1000 filas por petición: pide páginas hasta agotar. */
async function paged<T>(page: (from: number, to: number) => PromiseLike<{ data: T[] | null; error: unknown }>): Promise<T[]> {
  const out: T[] = [];
  for (let from = 0; from < 20000; from += 1000) {
    const { data, error } = await page(from, from + 999);
    if (error) throw error;
    out.push(...(data ?? []));
    if (!data || data.length < 1000) break;
  }
  return out;
}

async function loadUniversities(): Promise<Uni[]> {
  const { data, error } = await getSupabase().from("university").select("id, code, name, city, latitude, longitude");
  if (error) throw error;
  return (data ?? [])
    .filter((u) => u.latitude != null && u.longitude != null)
    .map((u) => ({ id: u.id, code: u.code, name: u.name, city: u.city ?? "", lat: u.latitude!, lng: u.longitude! }));
}

async function loadGroups(q: string): Promise<Group[]> {
  const sb = getSupabase();
  const cols = "id, name, acronym, area, university_id";
  const p = pattern(q);
  if (!p) {
    return (await paged((a, b) => sb.from("research_group").select(cols).eq("active", true).order("id").range(a, b))) as Group[];
  }
  const [byGroup, byLine] = await Promise.all([
    paged((a, b) =>
      sb
        .from("research_group")
        .select(cols)
        .eq("active", true)
        .or(`name.ilike.${p},area.ilike.${p},description.ilike.${p}`)
        .order("id")
        .range(a, b),
    ),
    paged((a, b) => sb.from("research_line").select("group_id").or(`name.ilike.${p},description.ilike.${p}`).order("id").range(a, b)),
  ]);
  const found = new Map(byGroup.map((g) => [g.id, g as Group]));
  const extra = [...new Set(byLine.map((l) => l.group_id))].filter((id) => !found.has(id));
  for (let i = 0; i < extra.length; i += 300) {
    const { data } = await sb.from("research_group").select(cols).eq("active", true).in("id", extra.slice(i, i + 300));
    for (const g of data ?? []) found.set(g.id, g as Group);
  }
  return [...found.values()];
}

async function loadOpportunities(q: string): Promise<Opp[]> {
  const sb = getSupabase();
  const { data, error } = await sb
    .from("opportunity")
    .select("id, title, type, deadline, url, description, status")
    .in("status", ["open", "upcoming"])
    .range(0, 1999);
  if (error) throw error;
  const nq = norm(q.trim());
  // Con tema: cuenta la oportunidad si su texto lo menciona o si está vinculada a un grupo de ese tema.
  const topicGroups = nq ? new Set((await loadGroups(q)).map((g) => g.id)) : null;
  const all = data ?? [];
  const links: { opportunity_id: number; group_id: number }[] = [];
  const ids = all.map((o) => o.id);
  for (let i = 0; i < ids.length; i += 300) {
    const r = await sb.from("opportunity_group").select("opportunity_id, group_id").in("opportunity_id", ids.slice(i, i + 300));
    links.push(...(r.data ?? []));
  }
  const groupIds = [...new Set(links.map((l) => l.group_id))];
  const uniOf = new Map<number, number>();
  for (let i = 0; i < groupIds.length; i += 300) {
    const r = await sb.from("research_group").select("id, university_id").in("id", groupIds.slice(i, i + 300));
    for (const g of r.data ?? []) uniOf.set(g.id, g.university_id);
  }
  const opps = all.filter(
    (o) =>
      !nq ||
      norm(`${o.title} ${o.description ?? ""}`).includes(nq) ||
      links.some((l) => l.opportunity_id === o.id && topicGroups!.has(l.group_id)),
  );
  return opps
    .map((o) => ({
      id: o.id,
      title: o.title,
      type: o.type,
      deadline: o.deadline,
      url: o.url,
      universityIds: [...new Set(links.filter((l) => l.opportunity_id === o.id).map((l) => uniOf.get(l.group_id)!).filter(Boolean))],
    }))
    .filter((o) => o.universityIds.length > 0);
}

export function ResearchMap({ initialQuery = "" }: { initialQuery?: string }) {
  const [draft, setDraft] = useState(initialQuery);
  const [query, setQuery] = useState(initialQuery);
  const [layer, setLayer] = useState<Layer>("groups");
  const [unis, setUnis] = useState<Uni[]>([]);
  const [groups, setGroups] = useState<Group[] | null>(null);
  const [opps, setOpps] = useState<Opp[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadUniversities().then(setUnis, () => setError("No se han podido cargar las universidades."));
  }, []);

  useEffect(() => {
    let alive = true;
    setGroups(null);
    setOpps(null);
    setError(null);
    const run = layer === "groups" ? loadGroups(query).then((g) => alive && setGroups(g)) : loadOpportunities(query).then((o) => alive && setOpps(o));
    run.catch(() => alive && setError("No se han podido cargar los datos. Inténtalo de nuevo."));
    return () => {
      alive = false;
    };
  }, [query, layer]);

  const counts = useMemo(() => {
    const m = new Map<number, number>();
    if (layer === "groups") for (const g of groups ?? []) m.set(g.university_id, (m.get(g.university_id) ?? 0) + 1);
    else for (const o of opps ?? []) for (const u of o.universityIds) m.set(u, (m.get(u) ?? 0) + 1);
    return m;
  }, [layer, groups, opps]);

  const loading = layer === "groups" ? groups === null : opps === null;
  const total = layer === "groups" ? (groups?.length ?? 0) : (opps?.length ?? 0);
  const ranked = [...unis].sort((a, b) => (counts.get(b.id) ?? 0) - (counts.get(a.id) ?? 0));
  const max = Math.max(1, ...counts.values());
  const sel = unis.find((u) => u.id === selected) ?? null;

  function submit(q: string) {
    setDraft(q);
    setQuery(q.trim());
    setSelected(null);
  }

  return (
    <div className="grid min-h-[calc(100dvh-3.5rem)] lg:h-dvh lg:min-h-0 lg:grid-cols-[24rem_1fr]">
      {/* Panel */}
      <aside className="flex min-h-0 flex-col border-b border-rule bg-paper lg:border-r lg:border-b-0">
        <div className="border-b border-rule p-4">
          <h1 className="text-xl font-semibold tracking-tight">Mapa de la investigación</h1>
          <p className="mt-1 text-sm text-ink-subtle">Busca un área o tema y mira dónde se investiga.</p>
          <form
            role="search"
            onSubmit={(e) => {
              e.preventDefault();
              submit(draft);
            }}
            className="mt-3 flex items-center gap-2 rounded-xl border border-rule-strong bg-paper px-3 focus-within:border-ink-subtle"
          >
            <Search aria-hidden className="size-4 shrink-0 text-ink-subtle" />
            <label htmlFor="map-q" className="sr-only">
              Área o tema
            </label>
            <input
              id="map-q"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Robótica, agua, cáncer…"
              className="h-10 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-ink-subtle focus-visible:outline-none"
            />
            {draft && (
              <button type="button" aria-label="Borrar búsqueda" onClick={() => submit("")} className="text-ink-subtle hover:text-ink">
                <X className="size-4" />
              </button>
            )}
          </form>
          <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Temas frecuentes">
            {TOPICS.map((t) => (
              <li key={t}>
                <button
                  type="button"
                  onClick={() => submit(t)}
                  className={cn(
                    "rounded-full border px-2.5 py-1 text-xs transition-colors",
                    norm(query) === norm(t)
                      ? "border-ink bg-ink text-paper"
                      : "border-rule text-ink-muted hover:border-rule-strong hover:text-ink",
                  )}
                >
                  {t}
                </button>
              </li>
            ))}
          </ul>
          <div role="tablist" aria-label="Qué mostrar" className="mt-4 grid grid-cols-2 rounded-lg bg-paper-deep p-1 text-sm">
            {(["groups", "opportunities"] as Layer[]).map((l) => (
              <button
                key={l}
                role="tab"
                aria-selected={layer === l}
                onClick={() => {
                  setLayer(l);
                  setSelected(null);
                }}
                className={cn(
                  "h-8 rounded-md font-medium transition-colors",
                  layer === l ? "bg-paper text-ink shadow-[var(--shadow-card)]" : "text-ink-subtle hover:text-ink",
                )}
              >
                {l === "groups" ? "Grupos" : "Oportunidades abiertas"}
              </button>
            ))}
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-4" aria-live="polite">
          {error ? (
            <p className="rounded-lg bg-oxide-wash p-3 text-sm text-oxide">{error}</p>
          ) : loading ? (
            <div className="space-y-3">
              <Skeleton className="h-4 w-2/3" />
              {Array.from({ length: 6 }, (_, i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          ) : sel ? (
            <UniversityDetail
              uni={sel}
              layer={layer}
              groups={(groups ?? []).filter((g) => g.university_id === sel.id)}
              opps={(opps ?? []).filter((o) => o.universityIds.includes(sel.id))}
              query={query}
              onBack={() => setSelected(null)}
            />
          ) : (
            <>
              <p className="text-sm text-ink-muted">
                <strong className="tabular font-semibold text-ink">{total.toLocaleString("es-ES")}</strong>{" "}
                {layer === "groups" ? (total === 1 ? "grupo" : "grupos") : total === 1 ? "oportunidad" : "oportunidades"}
                {query ? (
                  <>
                    {" "}sobre <strong className="font-medium text-ink">«{query}»</strong>
                  </>
                ) : (
                  " en total"
                )}{" "}
                en <span className="tabular">{[...counts.values()].filter(Boolean).length}</span> universidades
              </p>
              {total === 0 && (
                <p className="mt-3 text-sm text-ink-subtle">
                  No hay resultados. Prueba con otra palabra o un tema más general.
                </p>
              )}
              <ul className="mt-3 space-y-1">
                {ranked.map((u) => {
                  const n = counts.get(u.id) ?? 0;
                  return (
                    <li key={u.id}>
                      <button
                        type="button"
                        onClick={() => setSelected(u.id)}
                        disabled={n === 0}
                        className="group flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left transition-colors hover:bg-paper-deep disabled:opacity-40 disabled:hover:bg-transparent"
                      >
                        <UniversityLogo code={u.code} name={u.name} size="sm" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-medium text-ink">{u.name}</span>
                          <span className="mt-1 block h-1 overflow-hidden rounded-full bg-paper-edge">
                            <span className="block h-full rounded-full bg-prussian" style={{ width: `${(100 * n) / max}%` }} />
                          </span>
                        </span>
                        <span className="tabular w-10 text-right text-sm text-ink-muted">{n}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </div>
      </aside>

      {/* Mapa */}
      <div className="relative min-h-[60vh] lg:min-h-0">
        <LeafletMap unis={unis} counts={counts} max={max} selected={selected} onSelect={setSelected} />
      </div>
    </div>
  );
}

function UniversityDetail({
  uni,
  layer,
  groups,
  opps,
  query,
  onBack,
}: {
  uni: Uni;
  layer: Layer;
  groups: Group[];
  opps: Opp[];
  query: string;
  onBack: () => void;
}) {
  const shown = groups.slice(0, 50);
  return (
    <div>
      <button type="button" onClick={onBack} className="text-sm text-ink-subtle hover:text-ink">
        ← Todas las universidades
      </button>
      <div className="mt-3 flex items-center gap-3">
        <UniversityLogo code={uni.code} name={uni.name} />
        <div className="min-w-0">
          <h2 className="truncate font-semibold">{uni.name}</h2>
          <p className="text-sm text-ink-subtle">{uni.city}</p>
        </div>
      </div>
      <p className="mt-4 text-sm text-ink-muted">
        {layer === "groups"
          ? `${groups.length} ${groups.length === 1 ? "grupo" : "grupos"}${query ? ` sobre «${query}»` : ""}`
          : `${opps.length} ${opps.length === 1 ? "oportunidad abierta" : "oportunidades abiertas"}${query ? ` sobre «${query}»` : ""}`}
      </p>
      {layer === "groups" ? (
        <ul className="mt-2 divide-y divide-rule rounded-xl border border-rule">
          {shown.map((g) => (
            <li key={g.id}>
              <Link href={`/grupos/${g.id}`} className="group flex items-center gap-2 px-3 py-2.5 hover:bg-paper-deep">
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-ink">{g.name}</span>
                  {g.area && <span className="block truncate text-xs text-ink-subtle">{g.area}</span>}
                </span>
                <ChevronRight aria-hidden className="size-4 shrink-0 text-ink-subtle group-hover:text-ink" />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <ul className="mt-2 divide-y divide-rule rounded-xl border border-rule">
          {opps.map((o) => (
            <li key={o.id}>
              <a href={o.url} target="_blank" rel="noopener noreferrer" className="group block px-3 py-2.5 hover:bg-paper-deep">
                <span className="flex items-start gap-2">
                  <span className="min-w-0 flex-1 text-sm font-medium text-ink">{o.title}</span>
                  <ExternalLink aria-hidden className="mt-0.5 size-3.5 shrink-0 text-ink-subtle" />
                </span>
                <span className="mt-0.5 block text-xs text-ink-subtle">
                  {OPPORTUNITY_TYPE_LABEL[o.type] ?? o.type}
                  {o.deadline ? ` · Plazo: ${dateFmt.format(new Date(o.deadline))}` : ""}
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
      {layer === "groups" && (
        <Link
          href={`/explorar?${new URLSearchParams({ university: uni.code, ...(query ? { q: query } : {}) })}`}
          className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-prussian hover:underline"
        >
          {groups.length > shown.length ? `Ver los ${groups.length} en el explorador` : "Abrir en el explorador"}
          <ChevronRight aria-hidden className="size-4" />
        </Link>
      )}
    </div>
  );
}

/** Mapa base Leaflet con teselas CARTO (claro/oscuro según el tema) y un círculo por universidad. */
function LeafletMap({
  unis,
  counts,
  max,
  selected,
  onSelect,
}: {
  unis: Uni[];
  counts: Map<number, number>;
  max: number;
  selected: number | null;
  onSelect: (id: number) => void;
}) {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<import("leaflet").Map | null>(null);
  const layerRef = useRef<import("leaflet").LayerGroup | null>(null);
  const LRef = useRef<typeof import("leaflet") | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let disposed = false;
    import("leaflet").then((L) => {
      if (disposed || !el.current || mapRef.current) return;
      LRef.current = L;
      const dark = document.documentElement.dataset.theme === "dark";
      const map = L.map(el.current, { zoomControl: false, attributionControl: true, scrollWheelZoom: true }).setView([40.2, -3.6], 6);
      L.control.zoom({ position: "bottomright" }).addTo(map);
      // Teselas de OpenStreetMap atenuadas en gris (globals.css) para que el dato sea lo único con color.
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 18,
        className: dark ? "map-tiles map-tiles-dark" : "map-tiles",
      }).addTo(map);
      layerRef.current = L.layerGroup().addTo(map);
      mapRef.current = map;
      setReady(true);
    });
    return () => {
      disposed = true;
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const L = LRef.current;
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!ready || !L || !map || !layer) return;
    layer.clearLayers();
    for (const u of unis) {
      const n = counts.get(u.id) ?? 0;
      const size = n === 0 ? 14 : Math.round(22 + 34 * Math.sqrt(n / max));
      const on = u.id === selected;
      const icon = L.divIcon({
        className: "",
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
        html: `<div class="research-pin${on ? " is-on" : ""}${n === 0 ? " is-empty" : ""}" style="width:${size}px;height:${size}px">${n > 0 ? n : ""}</div>`,
      });
      L.marker([u.lat, u.lng], { icon, title: `${u.name}: ${n}`, keyboard: true, riseOnHover: true })
        .on("click", () => n > 0 && onSelect(u.id))
        .bindTooltip(`<strong>${u.code}</strong> · ${u.city}`, { direction: "top", offset: [0, -size / 2] })
        .addTo(layer);
    }
  }, [ready, unis, counts, max, selected, onSelect]);

  useEffect(() => {
    const u = unis.find((x) => x.id === selected);
    if (mapRef.current && u) mapRef.current.flyTo([u.lat, u.lng], 9, { duration: 0.8 });
    else if (mapRef.current && selected === null) mapRef.current.flyTo([40.2, -3.6], 6, { duration: 0.8 });
  }, [selected, unis]);

  return <div ref={el} className="absolute inset-0 z-0" aria-label="Mapa de universidades" role="region" />;
}
