"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ButtonLink, GerminatingPlate, Specimen, Stat, StatRow, buildSpecimen, cn } from "@/components/ui";
import { split } from "@/components/ui/specimen-geometry";
import { apiBaseUrl, withTimeout } from "@/lib/api";
import type { NetworkEdge, NetworkNode, NetworkResponse, UniversitySummary } from "@/types/domain";
import { CANARY_BOX, GRATICULE, LAND_PATHS, VIEW_H, VIEW_W, hypha, project } from "./geo";
import { layoutGroups } from "./layout";

type Box = { x: number; y: number; w: number; h: number };
type Pt = [number, number];
type Uni = UniversitySummary & { pt: Pt };

const SPAIN: Box = { x: 0, y: 0, w: VIEW_W, h: VIEW_H };
const nf = new Intl.NumberFormat("es-ES");

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(`${apiBaseUrl()}${path}`, { signal: withTimeout(signal) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()) as T;
}

/** Interpola el viewBox (salvo con prefers-reduced-motion). */
function useViewBox(target: Box, reduce: boolean | null): Box {
  const [box, setBox] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (reduce) {
      from.current = target;
      setBox(target);
      return;
    }
    const start = performance.now();
    const a = from.current;
    let raf = 0;
    const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 900);
      const e = ease(t);
      const b = {
        x: a.x + (target.x - a.x) * e,
        y: a.y + (target.y - a.y) * e,
        w: a.w + (target.w - a.w) * e,
        h: a.h + (target.h - a.h) * e,
      };
      from.current = b;
      setBox(b);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, reduce]);
  return box;
}

/** Espécimen en miniatura para el mapa: solo tallo y hojas, sin animación. */
function MiniSpecimen({
  node,
  x,
  y,
  size,
  active,
}: {
  node: NetworkNode;
  x: number;
  y: number;
  size: number;
  active: boolean;
}) {
  const g = useMemo(
    () =>
      buildSpecimen({ id: node.id, lines: node.lines, researchers: node.researchers, publications: node.publications }),
    [node],
  );
  const s = size / 240;
  return (
    <g transform={`translate(${x - 120 * s} ${y - 252 * s}) scale(${s})`} aria-hidden>
      <path d={g.stem} stroke="var(--ink)" strokeWidth={active ? 5 : 3} fill="none" strokeLinecap="round" />
      {g.leaves.map((l) => {
        const b = split(l.body);
        return (
          <path
            key={l.key}
            transform={b.transform}
            d={b.d}
            fill={active ? "var(--chlorophyll)" : `var(--sp-${g.family})`}
            fillOpacity={active ? 0.9 : 0.35}
            stroke="var(--ink)"
            strokeWidth={2.5}
          />
        );
      })}
    </g>
  );
}

export function Atlas() {
  const reduce = useReducedMotion();
  const [unis, setUnis] = useState<Uni[] | null>(null);
  const [unplaced, setUnplaced] = useState<UniversitySummary[]>([]);
  const [net, setNet] = useState<NetworkResponse | null>(null);
  const [uniNet, setUniNet] = useState<Record<string, NetworkResponse>>({});
  const [error, setError] = useState<string | null>(null);
  const [selUni, setSelUni] = useState<string | null>(null);
  const [selGroup, setSelGroup] = useState<number | null>(null);
  const [selArea, setSelArea] = useState<string | null>(null);
  const [mycelium, setMycelium] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const ctl = new AbortController();
    setError(null);
    getJson<UniversitySummary[]>("/universities", ctl.signal)
      .then((list) => {
        setUnis(
          list
            .filter((u) => u.latitude != null && u.longitude != null)
            .map((u) => ({ ...u, pt: project([u.longitude as number, u.latitude as number]) })),
        );
        setUnplaced(list.filter((u) => u.latitude == null || u.longitude == null));
      })
      .catch((e) => !ctl.signal.aborted && setError(String(e?.message ?? e)));
    // El micelio es opcional: si falla o está vacío, la capa simplemente no aparece.
    getJson<NetworkResponse>("/network?limit=600", ctl.signal)
      .then(setNet)
      .catch(() => setNet({ nodes: [], edges: [], truncated: false }));
    return () => ctl.abort();
  }, [attempt]);

  useEffect(() => {
    if (!selUni || uniNet[selUni]) return;
    const ctl = new AbortController();
    getJson<NetworkResponse>(`/network?university=${encodeURIComponent(selUni)}&limit=400`, ctl.signal)
      .then((r) => setUniNet((m) => ({ ...m, [selUni]: r })))
      .catch(
        () => !ctl.signal.aborted && setUniNet((m) => ({ ...m, [selUni]: { nodes: [], edges: [], truncated: false } })),
      );
    return () => ctl.abort();
  }, [selUni, uniNet]);

  const uniBy = useMemo(() => new Map((unis ?? []).map((u) => [u.code, u])), [unis]);
  const uni = selUni ? uniBy.get(selUni) : undefined;
  const local = selUni ? uniNet[selUni] : undefined;

  // Nodos conocidos (global + universidad abierta) para resolver extremos de aristas.
  const nodeBy = useMemo(() => {
    const m = new Map<number, NetworkNode>();
    for (const n of net?.nodes ?? []) m.set(n.id, n);
    for (const r of Object.values(uniNet)) for (const n of r.nodes) m.set(n.id, n);
    return m;
  }, [net, uniNet]);

  const layout = useMemo(() => {
    if (!uni || !local) return null;
    const own = local.nodes.filter((n) => n.university_code === uni.code);
    return layoutGroups(own, uni.pt[0], uni.pt[1]);
  }, [uni, local]);

  const groupPos = useMemo(() => new Map(layout?.placed.map((p) => [p.node.id, [p.x, p.y] as Pt]) ?? []), [layout]);

  const target: Box = useMemo(() => {
    if (!uni) return SPAIN;
    const r = Math.max(layout?.radius ?? 20, 22) + 14;
    const w = Math.max(2 * r * (VIEW_W / VIEW_H), 2 * r);
    const h = (w * VIEW_H) / VIEW_W;
    return { x: uni.pt[0] - w / 2, y: uni.pt[1] - h / 2, w, h };
  }, [uni, layout]);
  const box = useViewBox(target, reduce);
  const scale = VIEW_W / box.w; // px de viewBox por unidad
  const u = 1 / scale; // grosor de 1 "px de lámina" en unidades del mapa

  // Micelio a escala nacional: aristas entre universidades distintas, agregadas.
  const uniEdges = useMemo(() => {
    const agg = new Map<string, { a: string; b: string; w: number }>();
    for (const e of net?.edges ?? []) {
      const a = nodeBy.get(e.source)?.university_code;
      const b = nodeBy.get(e.target)?.university_code;
      if (!a || !b || a === b) continue;
      const [x, y] = a < b ? [a, b] : [b, a];
      const k = `${x}-${y}`;
      agg.set(k, { a: x, b: y, w: (agg.get(k)?.w ?? 0) + e.weight });
    }
    return [...agg.values()].filter((e) => uniBy.has(e.a) && uniBy.has(e.b));
  }, [net, nodeBy, uniBy]);

  const localEdges: { e: NetworkEdge; a: Pt; b: Pt }[] = useMemo(() => {
    if (!local) return [];
    const out: { e: NetworkEdge; a: Pt; b: Pt }[] = [];
    for (const e of local.edges) {
      const pa = groupPos.get(e.source) ?? uniBy.get(nodeBy.get(e.source)?.university_code ?? "")?.pt;
      const pb = groupPos.get(e.target) ?? uniBy.get(nodeBy.get(e.target)?.university_code ?? "")?.pt;
      if (pa && pb) out.push({ e, a: pa, b: pb });
    }
    return out;
  }, [local, groupPos, uniBy, nodeBy]);

  const hasMycelium = (net?.edges.length ?? 0) > 0 || (local?.edges.length ?? 0) > 0;
  const maxW = Math.max(1, ...uniEdges.map((e) => e.w), ...localEdges.map((l) => l.e.weight));
  const maxGroups = Math.max(1, ...(unis ?? []).map((x) => x.groups));

  const group = selGroup != null ? nodeBy.get(selGroup) : undefined;
  const partners = useMemo(() => {
    if (selGroup == null) return [];
    const all = [...(local?.edges ?? []), ...(net?.edges ?? [])];
    const seen = new Map<number, NetworkEdge>();
    for (const e of all) {
      if (e.source !== selGroup && e.target !== selGroup) continue;
      seen.set(e.source === selGroup ? e.target : e.source, e);
    }
    return [...seen.entries()]
      .map(([id, e]) => ({ node: nodeBy.get(id), e }))
      .filter((p): p is { node: NetworkNode; e: NetworkEdge } => !!p.node)
      .sort((a, b) => b.e.weight - a.e.weight);
  }, [selGroup, local, net, nodeBy]);

  const openUni = useCallback((code: string | null) => {
    setSelUni(code);
    setSelGroup(null);
    setSelArea(null);
  }, []);
  const openGroup = useCallback(
    (n: NetworkNode) => {
      if (n.university_code !== selUni) setSelUni(n.university_code);
      setSelArea(null);
      setSelGroup(n.id);
    },
    [selUni],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (selGroup != null) setSelGroup(null);
      else if (selUni) openUni(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selGroup, selUni, openUni]);

  if (error) {
    return (
      <div role="alert" className="max-w-xl border border-oxide bg-oxide-wash p-6 text-oxide">
        <p className="folio">Atlas no disponible</p>
        <p className="mt-2 text-base">No hemos podido cargar las universidades ({error}).</p>
        <button
          type="button"
          onClick={() => setAttempt((n) => n + 1)}
          className="mt-4 border border-oxide px-4 py-2 text-sm transition-colors duration-200 hover:bg-oxide hover:text-paper"
        >
          Reintentar
        </button>
      </div>
    );
  }
  if (!unis) return <GerminatingPlate label="Dibujando el atlas…" />;

  const totalGroups = unis.reduce((s, x) => s + x.groups, 0) + unplaced.reduce((s, x) => s + x.groups, 0);
  const ownNodes = layout?.placed.map((p) => p.node) ?? [];
  const areaList = layout?.areas ?? [];
  const level = group ? "Grupo" : uni ? "Universidad" : "España";

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* ——— Lámina ——— */}
      <figure className="lg:col-span-8">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <nav aria-label="Nivel del atlas" className="folio flex flex-wrap items-center gap-2 text-ink-subtle">
            <button type="button" onClick={() => openUni(null)} className={cn("hover:text-ink", !uni && "text-ink")}>
              España
            </button>
            {uni && (
              <>
                <span aria-hidden>/</span>
                <button
                  type="button"
                  onClick={() => setSelGroup(null)}
                  className={cn("hover:text-ink", !group && "text-ink")}
                >
                  {uni.code}
                </button>
              </>
            )}
            {group && (
              <>
                <span aria-hidden>/</span>
                <span className="text-ink">{group.acronym ?? `Grupo ${group.id}`}</span>
              </>
            )}
          </nav>
          {hasMycelium && (
            <button
              type="button"
              aria-pressed={mycelium}
              onClick={() => setMycelium((m) => !m)}
              className={cn(
                "folio inline-flex h-8 items-center gap-2 border px-3 transition-colors duration-200",
                mycelium ? "border-ink text-ink" : "border-rule text-ink-subtle hover:border-ink",
              )}
            >
              <svg
                aria-hidden
                viewBox="0 0 20 10"
                className="h-2.5 w-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1"
              >
                <path d="M1 8Q6 1 10 5T19 2" />
              </svg>
              Micelio {mycelium ? "visible" : "oculto"}
            </button>
          )}
        </div>

        <div className="relative overflow-hidden rounded-[var(--radius-plate)] border border-rule bg-paper-deep">
          <svg
            viewBox={`${box.x} ${box.y} ${box.w} ${box.h}`}
            className="block h-auto w-full touch-manipulation select-none"
            role="img"
            aria-label={`Mapa de ${uni ? uni.name : "España"} a tinta. Usa el índice del atlas para navegar con teclado o lector de pantalla.`}
            onClick={(e) => {
              if (e.target === e.currentTarget && uni) openUni(null);
            }}
          >
            {/* Retícula */}
            <g stroke="var(--rule)" strokeWidth={0.6 * u} fill="none">
              {GRATICULE.map((g) => (
                <path key={g.label} d={g.d} strokeDasharray={`${2 * u} ${3 * u}`} />
              ))}
            </g>
            <g
              fontFamily="var(--font-mono)"
              fontSize={7 * u}
              fill="var(--ink-subtle)"
              letterSpacing={0.5 * u}
              aria-hidden
            >
              {GRATICULE.map((g) => (
                <text key={g.label} x={g.at[0]} y={g.at[1]} textAnchor="middle">
                  {g.label}
                </text>
              ))}
            </g>

            {/* Tierra: papel con contorno a tinta y sombreado de costa (rayado) */}
            <defs>
              <pattern
                id="atlas-hatch"
                width={4 * u}
                height={4 * u}
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(35)"
              >
                <path d={`M0 0V${4 * u}`} stroke="var(--rule)" strokeWidth={0.6 * u} />
              </pattern>
            </defs>
            <g>
              {LAND_PATHS.map((d, i) => (
                <path key={`s${i}`} d={d} fill="none" stroke="var(--rule)" strokeWidth={5 * u} strokeLinejoin="round" />
              ))}
              {LAND_PATHS.map((d, i) => (
                <path
                  key={`l${i}`}
                  d={d}
                  fill="var(--paper)"
                  stroke="var(--ink)"
                  strokeWidth={0.9 * u}
                  strokeLinejoin="round"
                />
              ))}
              {LAND_PATHS.map((d, i) => (
                <path key={`h${i}`} d={d} fill="url(#atlas-hatch)" opacity={0.5} />
              ))}
            </g>
            <rect
              x={CANARY_BOX.x}
              y={CANARY_BOX.y}
              width={CANARY_BOX.w}
              height={CANARY_BOX.h}
              fill="none"
              stroke="var(--ink-subtle)"
              strokeWidth={0.6 * u}
            />
            <text
              x={CANARY_BOX.x + 6}
              y={CANARY_BOX.y + CANARY_BOX.h - 6}
              fontFamily="var(--font-mono)"
              fontSize={7 * u}
              fill="var(--ink-subtle)"
            >
              CANARIAS
            </text>

            {/* Micelio nacional */}
            {mycelium && !uni && (
              <g fill="none" stroke="var(--ink-muted)" strokeLinecap="round" aria-hidden>
                {uniEdges.map((e, i) => {
                  const a = uniBy.get(e.a)!.pt;
                  const b = uniBy.get(e.b)!.pt;
                  return (
                    <motion.path
                      key={`${e.a}-${e.b}`}
                      d={hypha(a, b, `${e.a}${e.b}`)}
                      strokeWidth={(0.4 + 1.4 * Math.sqrt(e.w / maxW)) * u}
                      strokeOpacity={0.35 + 0.45 * (e.w / maxW)}
                      initial={reduce ? false : { pathLength: 0 }}
                      animate={{ pathLength: 1 }}
                      transition={{ duration: 1.4, delay: 0.04 * i, ease: [0.65, 0, 0.35, 1] }}
                    />
                  );
                })}
              </g>
            )}

            {/* Zoom universidad: áreas y grupos */}
            {uni && layout && (
              <g>
                {mycelium && (
                  <g fill="none" stroke="var(--ink-muted)" strokeLinecap="round" aria-hidden>
                    {localEdges.map(({ e, a, b }) => {
                      const hot = selGroup != null && (e.source === selGroup || e.target === selGroup);
                      return (
                        <motion.path
                          key={`${e.source}-${e.target}`}
                          d={hypha(a, b, `${e.source}-${e.target}`)}
                          stroke={hot ? "var(--chlorophyll)" : "var(--ink-muted)"}
                          strokeWidth={(hot ? 1.2 : 0.35 + 0.9 * Math.sqrt(e.weight / maxW)) * u}
                          strokeOpacity={selGroup != null && !hot ? 0.18 : 0.6}
                          initial={reduce ? false : { pathLength: 0 }}
                          animate={{ pathLength: 1 }}
                          transition={{ duration: 1.1, ease: [0.65, 0, 0.35, 1] }}
                        />
                      );
                    })}
                  </g>
                )}
                {layout.areas.map((a) => {
                  const anchor = Math.cos(a.angle) > 0.3 ? "start" : Math.cos(a.angle) < -0.3 ? "end" : "middle";
                  const dim = selArea && selArea !== a.area;
                  return (
                    <text
                      key={a.area}
                      x={a.x}
                      y={a.y}
                      textAnchor={anchor}
                      dominantBaseline="middle"
                      fontFamily="var(--font-display)"
                      fontStyle="italic"
                      fontSize={9 * u}
                      fill={selArea === a.area ? "var(--chlorophyll)" : "var(--ink-muted)"}
                      opacity={dim ? 0.35 : 1}
                      className="cursor-pointer"
                      onClick={() => setSelArea(selArea === a.area ? null : a.area)}
                      aria-hidden
                    >
                      {a.area.length > 32 ? `${a.area.slice(0, 30)}…` : a.area}
                    </text>
                  );
                })}
                {layout.placed.map((p) => {
                  const on = p.node.id === selGroup;
                  const dim = selArea != null && (p.node.area ?? "Sin área") !== selArea;
                  return (
                    <g
                      key={p.node.id}
                      opacity={dim ? 0.25 : 1}
                      className="cursor-pointer"
                      onClick={() => setSelGroup(p.node.id)}
                      aria-hidden
                    >
                      <circle cx={p.x} cy={p.y} r={2.4} fill="transparent" />
                      <MiniSpecimen node={p.node} x={p.x} y={p.y + 1.6} size={on ? 7 : 4.6} active={on} />
                      {on && (
                        <circle
                          cx={p.x}
                          cy={p.y}
                          r={3.6}
                          fill="none"
                          stroke="var(--chlorophyll)"
                          strokeWidth={0.8 * u}
                        />
                      )}
                    </g>
                  );
                })}
              </g>
            )}

            {/* Sellos de universidad */}
            <g aria-hidden>
              {unis.map((x) => {
                const r = 3 + 6 * Math.sqrt(x.groups / maxGroups);
                const on = x.code === selUni;
                const hidden = uni && !on;
                return (
                  <g
                    key={x.code}
                    className="cursor-pointer"
                    opacity={hidden ? 0.45 : 1}
                    onClick={() => openUni(on ? null : x.code)}
                  >
                    <circle
                      cx={x.pt[0]}
                      cy={x.pt[1]}
                      r={r * u}
                      fill={on ? "var(--chlorophyll)" : "var(--paper)"}
                      stroke="var(--ink)"
                      strokeWidth={0.9 * u}
                    />
                    <circle
                      cx={x.pt[0]}
                      cy={x.pt[1]}
                      r={(r - 1.6) * u}
                      fill="none"
                      stroke={on ? "var(--paper)" : "var(--ink)"}
                      strokeWidth={0.5 * u}
                      strokeDasharray={`${1 * u} ${1.2 * u}`}
                    />
                    {(!uni || on) && (
                      <text
                        x={x.pt[0] + r * u + 3 * u}
                        y={x.pt[1] - 2 * u}
                        fontFamily="var(--font-mono)"
                        fontSize={8 * u}
                        fill="var(--ink)"
                        letterSpacing={0.4 * u}
                      >
                        {x.code}
                        <tspan x={x.pt[0] + r * u + 3 * u} dy={9 * u} fill="var(--ink-subtle)" fontSize={7 * u}>
                          {nf.format(x.groups)} gr.
                        </tspan>
                      </text>
                    )}
                  </g>
                );
              })}
            </g>

            {/* Rosa de los vientos y escala, fijas a la lámina */}
            {!uni && (
              <g transform="translate(628 60)" stroke="var(--ink)" fill="none" strokeWidth={0.8} aria-hidden>
                <path d="M0 -22L4 0L0 22L-4 0Z" />
                <path d="M0 -22L4 0H-4Z" fill="var(--ink)" />
                <path d="M-14 0H14" strokeWidth={0.5} />
                <text
                  y={-27}
                  textAnchor="middle"
                  fontFamily="var(--font-mono)"
                  fontSize={8}
                  fill="var(--ink)"
                  stroke="none"
                >
                  N
                </text>
              </g>
            )}
            {!uni && (
              <g
                transform="translate(470 500)"
                fontFamily="var(--font-mono)"
                fontSize={7}
                fill="var(--ink-subtle)"
                aria-hidden
              >
                <path d="M0 0H100" stroke="var(--ink)" strokeWidth={0.8} />
                {[0, 25, 50, 75, 100].map((t) => (
                  <path key={t} d={`M${t} 0V${t % 50 === 0 ? -4 : -2.5}`} stroke="var(--ink)" strokeWidth={0.8} />
                ))}
                <text y={12}>0</text>
                <text x={100} y={12} textAnchor="end">
                  ≈ 145 km
                </text>
              </g>
            )}
          </svg>
          {uni && !local && (
            <p role="status" className="folio absolute bottom-3 left-3 bg-paper px-2 py-1 text-ink-subtle">
              Recolectando grupos de {uni.code}…
            </p>
          )}
        </div>
        <figcaption className="folio mt-3 flex flex-wrap justify-between gap-2 text-ink-subtle">
          <span>Lám. I — Atlas del herbario · nivel: {level}</span>
          <span>
            {hasMycelium
              ? `Micelio: ${nf.format(net?.edges.length ?? 0)} conexiones por proyectos y publicaciones compartidos${net?.truncated ? " (las más fuertes)" : ""}`
              : "Micelio en recolección: aún no hay proyectos ni publicaciones compartidos"}
          </span>
        </figcaption>
      </figure>

      {/* ——— Panel lateral ——— */}
      <aside aria-labelledby="atlas-panel" className="lg:col-span-4">
        <div className="lg:sticky lg:top-24" aria-live="polite">
          <div className="rounded-[var(--radius-plate)] border border-rule bg-paper-deep p-5 sm:p-6">
            {group ? (
              <GroupPanel
                group={group}
                partners={partners}
                onPick={openGroup}
                uniName={uni?.name ?? group.university_code}
              />
            ) : uni ? (
              <div>
                <p className="folio text-ink-subtle">
                  {uni.code} · {uni.city}
                  {uni.region ? ` · ${uni.region}` : ""}
                </p>
                <h2
                  id="atlas-panel"
                  className="mt-2 font-display text-3xl leading-tight font-light [font-variation-settings:'opsz'_72]"
                >
                  {uni.name}
                </h2>
                <StatRow className="mt-6 grid-cols-2! sm:grid-cols-2!">
                  <Stat value={uni.groups} label="Grupos" />
                  <Stat value={areaList.length || "—"} label="Áreas" />
                </StatRow>
                {areaList.length > 0 && (
                  <div className="mt-6">
                    <p className="folio text-ink-subtle">Áreas (filtra el mapa)</p>
                    <ul className="mt-3 flex flex-wrap gap-2">
                      {areaList.map((a) => (
                        <li key={a.area}>
                          <button
                            type="button"
                            aria-pressed={selArea === a.area}
                            onClick={() => setSelArea(selArea === a.area ? null : a.area)}
                            className={cn(
                              "folio inline-flex h-7 items-center gap-2 border px-2.5 transition-colors duration-200",
                              selArea === a.area
                                ? "border-chlorophyll bg-chlorophyll-wash text-chlorophyll-ink"
                                : "border-rule text-ink-muted hover:border-ink",
                            )}
                          >
                            {a.area} <span className="tabular">{a.count}</span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <div className="mt-6 flex flex-wrap gap-3">
                  <ButtonLink href={`/universidades/${uni.code}`} variant="ink" size="sm" arrow>
                    Ver universidad
                  </ButtonLink>
                  <ButtonLink href={`/comparar?ids=${uni.code}`} variant="quiet" size="sm">
                    Comparar
                  </ButtonLink>
                </div>
                <p className="mt-6 text-sm text-ink-muted">
                  Pulsa un espécimen del mapa o elige un grupo en el índice. Esc vuelve atrás.
                </p>
              </div>
            ) : (
              <div>
                <p className="folio text-ink-subtle">Vista general</p>
                <h2 id="atlas-panel" className="mt-2 font-display text-3xl leading-tight font-light">
                  España, <em className="text-chlorophyll">en sellos</em>
                </h2>
                <StatRow className="mt-6 grid-cols-2! sm:grid-cols-2!">
                  <Stat value={unis.length + unplaced.length} label="Universidades" />
                  <Stat value={totalGroups} label="Grupos" />
                </StatRow>
                <p className="mt-6 text-sm leading-relaxed text-ink-muted">
                  Cada sello es una universidad; su tamaño crece con los grupos activos. Ábrela para ver sus áreas y sus
                  grupos como especímenes en miniatura.
                  {hasMycelium &&
                    " Las hifas finas unen universidades cuyos grupos comparten proyectos o publicaciones."}
                </p>
              </div>
            )}
          </div>
        </div>
      </aside>

      {/* ——— Índice: alternativa en texto ——— */}
      <section aria-labelledby="atlas-indice" className="border-t border-ink pt-6 lg:col-span-12">
        <h2 id="atlas-indice" className="folio text-ink">
          Índice del atlas <span className="text-ink-subtle">— la misma información, en lista</span>
        </h2>
        <ol className="mt-4 grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
          {[...unis, ...unplaced].map((x) => {
            const on = x.code === selUni;
            return (
              <li key={x.code} className="border-b border-rule">
                <button
                  type="button"
                  aria-expanded={on}
                  aria-controls={on ? "atlas-grupos" : undefined}
                  onClick={() => openUni(on ? null : x.code)}
                  disabled={!("pt" in x)}
                  className="flex w-full items-baseline justify-between gap-4 py-3 text-left transition-colors duration-200 hover:text-chlorophyll disabled:opacity-60"
                >
                  <span>
                    <span className="tabular mr-3 font-mono text-xs text-ink-subtle">{x.code}</span>
                    {x.name}
                  </span>
                  <span className="tabular shrink-0 font-mono text-sm">{nf.format(x.groups)}</span>
                </button>
                {on && (
                  <ul id="atlas-grupos" className="max-h-80 overflow-auto pb-3">
                    {!local && <li className="folio py-2 text-ink-subtle">Cargando grupos…</li>}
                    {ownNodes.map((n) => (
                      <li key={n.id}>
                        <button
                          type="button"
                          aria-current={n.id === selGroup ? "true" : undefined}
                          onClick={() => setSelGroup(n.id)}
                          className={cn(
                            "w-full py-1.5 pl-4 text-left text-sm transition-colors duration-200 hover:text-chlorophyll",
                            n.id === selGroup ? "text-chlorophyll" : "text-ink-muted",
                          )}
                        >
                          {n.name}
                          {n.area && <span className="text-ink-subtle"> · {n.area}</span>}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}

function GroupPanel({
  group,
  partners,
  onPick,
  uniName,
}: {
  group: NetworkNode;
  partners: { node: NetworkNode; e: NetworkEdge }[];
  onPick: (n: NetworkNode) => void;
  uniName: string;
}) {
  const compare = [group.id, ...partners.slice(0, 1).map((p) => p.node.id)].join(",");
  return (
    <div>
      <p className="folio text-ink-subtle">
        {group.university_code}
        {group.area ? ` · ${group.area}` : ""}
      </p>
      <h2
        id="atlas-panel"
        className="mt-2 font-display text-2xl leading-tight italic [font-variation-settings:'opsz'_48]"
      >
        {group.name}
      </h2>
      <div className="mx-auto mt-4 max-w-[11rem]">
        <Specimen
          key={group.id}
          data={{ id: group.id, lines: group.lines, researchers: group.researchers, publications: group.publications }}
        />
      </div>
      <StatRow className="mt-4 grid-cols-2! gap-y-5 sm:grid-cols-2!">
        <Stat value={group.lines} label="Líneas" />
        <Stat value={group.researchers} label="Investig." />
        <Stat value={group.publications} label="Public." />
        <Stat value={group.projects} label="Proyectos" />
      </StatRow>
      {partners.length > 0 && (
        <div className="mt-6">
          <p className="folio text-ink-subtle">Micelio · comparte con</p>
          <ul className="mt-2 max-h-48 overflow-auto">
            {partners.slice(0, 12).map(({ node, e }) => (
              <li key={node.id} className="border-b border-rule">
                <button
                  type="button"
                  onClick={() => onPick(node)}
                  className="flex w-full items-baseline justify-between gap-3 py-2 text-left text-sm hover:text-chlorophyll"
                >
                  <span>
                    {node.name} <span className="text-ink-subtle">· {node.university_code}</span>
                  </span>
                  <span className="tabular shrink-0 font-mono text-xs text-ink-subtle">
                    {e.shared_projects}P · {e.shared_publications}A
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <ButtonLink href={`/grupos/${group.id}`} size="sm" arrow>
          Abrir ficha
        </ButtonLink>
        <ButtonLink href={`/universidades/${group.university_code}`} variant="ink" size="sm">
          {uniName.length > 22 ? group.university_code : uniName}
        </ButtonLink>
        {partners.length > 0 && (
          <ButtonLink href={`/comparar?ids=${compare}`} variant="quiet" size="sm">
            Comparar
          </ButtonLink>
        )}
      </div>
    </div>
  );
}
