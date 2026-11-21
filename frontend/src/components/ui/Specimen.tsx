"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useMemo, useRef, useState, type PointerEvent } from "react";
import { cn } from "./cn";
import { buildSpecimen, GROUND_Y, H, split, W, type SpecimenData } from "./specimen-geometry";

export type { SpecimenData } from "./specimen-geometry";

const SDG_NAMES: Record<number, string> = {
  1: "fin de la pobreza", 2: "hambre cero", 3: "salud y bienestar", 4: "educación de calidad",
  5: "igualdad de género", 6: "agua limpia", 7: "energía asequible", 8: "trabajo decente",
  9: "industria e innovación", 10: "reducción de desigualdades", 11: "ciudades sostenibles",
  12: "producción responsable", 13: "acción por el clima", 14: "vida submarina",
  15: "vida de ecosistemas terrestres", 16: "paz y justicia", 17: "alianzas",
};

export function describeSpecimen(d: SpecimenData): string {
  const parts = [
    `${d.lines} ${d.lines === 1 ? "línea" : "líneas"} de investigación (hojas)`,
    `${d.researchers} investigadores (raíces)`,
    `${d.publications} publicaciones (anillos del tallo)`,
  ];
  if (d.sdg) parts.push(`ODS ${d.sdg}, ${SDG_NAMES[d.sdg] ?? ""}`);
  parts.push(d.active === false ? "en reposo" : "en flor");
  return `Lámina ilustrada del grupo: ${parts.join(", ")}.`;
}

/**
 * Espécimen: ilustración botánica generativa a tinta. Ver DESIGN.md §7.
 * - `animate`: dibuja el trazo al entrar en pantalla (desactivado con prefers-reduced-motion).
 * - `annotated`: añade nº de figura, regla de escala y leyenda mono de recuento.
 */
export function Specimen({
  data,
  figure,
  annotated = false,
  animate = true,
  className,
  title,
}: {
  data: SpecimenData;
  figure?: number | string;
  annotated?: boolean;
  animate?: boolean;
  className?: string;
  title?: string;
}) {
  const g = useMemo(() => buildSpecimen(data), [data]);
  const reduce = useReducedMotion();
  const draw = animate && !reduce;
  const fam = `var(--sp-${g.family})`;
  const label = title ?? describeSpecimen(data);

  // Coreografía: raíces → tallo → anillos → hojas → flor. ~2.4 s en total.
  const stroke = (delay: number, duration = 0.9) =>
    draw
      ? {
          initial: { pathLength: 0, opacity: 0 },
          whileInView: { pathLength: 1, opacity: 1 },
          viewport: { once: true, margin: "-10% 0px" },
          transition: {
            pathLength: { delay, duration, ease: [0.65, 0, 0.35, 1] as const },
            opacity: { delay, duration: 0.01 },
          },
        }
      : {};
  const wash = (delay: number, to: number) =>
    draw
      ? {
          initial: { fillOpacity: 0 },
          whileInView: { fillOpacity: to },
          viewport: { once: true, margin: "-10% 0px" },
          transition: { delay, duration: 0.8, ease: "easeOut" as const },
        }
      : { fillOpacity: to };

  const ink = "var(--ink)";
  const leafDelay = (i: number) => 1.0 + i * (0.9 / Math.max(g.leaves.length, 1));
  const topDelay = 1.0 + 0.9 + 0.2;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={label}
      className={cn("block h-auto w-full overflow-visible", className)}
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {/* Suelo: línea punteada de montaje */}
      <motion.path d={`M64 ${GROUND_Y}H176`} stroke={ink} strokeWidth={0.6} strokeDasharray="1 3.5" opacity={0.55} {...stroke(0, 0.5)} />

      {/* Raíces */}
      {g.roots.map((r, i) => (
        <motion.path key={`r${i}`} d={r.d} stroke={ink} strokeWidth={r.w} {...stroke(0.1 + (i % 6) * 0.05, 0.8)} />
      ))}

      {/* Tallo */}
      <motion.path d={g.stem} stroke={ink} strokeWidth={1.25} {...stroke(0.55, 0.9)} />

      {/* Anillos */}
      {g.rings.map((d, i) => (
        <motion.path key={`n${i}`} d={d} stroke={ink} strokeWidth={0.7} {...stroke(0.9 + i * 0.05, 0.3)} />
      ))}

      {/* Hojas */}
      {g.leaves.map((l, i) => {
        const b = split(l.body);
        const v = split(l.veins);
        return (
          <g key={l.key} transform={b.transform}>
            <motion.path d={b.d} fill={fam} stroke="none" {...wash(leafDelay(i) + 0.4, 0.16)} />
            <motion.path d={b.d} stroke={ink} strokeWidth={0.9} {...stroke(leafDelay(i), 0.7)} />
            <motion.path d={v.d} stroke={ink} strokeWidth={0.45} opacity={0.75} {...stroke(leafDelay(i) + 0.3, 0.6)} />
          </g>
        );
      })}

      {/* Flor */}
      {g.flower && (
        <g>
          {g.flower.petals.map((p, i) => {
            const s = split(p);
            return (
              <g key={`p${i}`} transform={s.transform}>
                <motion.path d={s.d} fill={fam} stroke="none" {...wash(topDelay + 0.5, 0.3)} />
                <motion.path d={s.d} stroke={ink} strokeWidth={0.85} {...stroke(topDelay + i * 0.06, 0.6)} />
              </g>
            );
          })}
          <motion.path d={g.flower.stamens} stroke={ink} strokeWidth={0.5} {...stroke(topDelay + 0.6, 0.4)} />
          <circle cx={g.flower.center.x} cy={g.flower.center.y} r={2.2} fill={ink} />
        </g>
      )}

      {/* Botón (en reposo) */}
      {g.bud && (
        <g transform={split(g.bud.body).transform}>
          <motion.path d={split(g.bud.body).d} fill={fam} stroke="none" {...wash(topDelay + 0.3, 0.22)} />
          <motion.path d={split(g.bud.body).d} stroke={ink} strokeWidth={0.9} {...stroke(topDelay, 0.6)} />
          <motion.path d={split(g.bud.sepals).d} stroke={ink} strokeWidth={0.7} {...stroke(topDelay + 0.2, 0.4)} />
        </g>
      )}

      {/* Cintas de montaje */}
      {g.tapes.map((t, i) => (
        <motion.rect
          key={`t${i}`}
          x={t.x}
          y={t.y}
          width={t.w}
          height={t.h}
          transform={`rotate(${t.rot} ${t.x + t.w / 2} ${t.y + t.h / 2})`}
          fill="var(--paper-edge)"
          opacity={0.85}
          {...(draw
            ? {
                initial: { opacity: 0 },
                whileInView: { opacity: 0.85 },
                viewport: { once: true },
                transition: { delay: 2.6 + i * 0.1, duration: 0.3 },
              }
            : {})}
        />
      ))}

      {annotated && (
        <g fontFamily="var(--font-mono)" fontSize={7} fill="var(--ink-subtle)" letterSpacing={0.6}>
          {figure !== undefined && <text x={8} y={14}>FIG. {figure}</text>}
          {/* Regla de escala */}
          <path d={`M8 ${H - 14}h40`} stroke="var(--ink-subtle)" strokeWidth={0.6} />
          {[0, 10, 20, 30, 40].map((x) => (
            <path key={x} d={`M${8 + x} ${H - 14}v${x % 20 === 0 ? -4 : -2.5}`} stroke="var(--ink-subtle)" strokeWidth={0.6} />
          ))}
          <text x={8} y={H - 4}>
            0 — 1 cm
          </text>
          <text x={W - 8} y={H - 4} textAnchor="end">
            {g.counts.leaves}H · {g.counts.roots}R · {g.counts.rings}A
          </text>
        </g>
      )}
    </svg>
  );
}

/**
 * Espécimen con lupa: en dispositivos con ratón, un círculo de aumento ×2.4 sigue
 * al puntero. Puramente decorativo (aria-hidden); la información está en el aria-label del SVG.
 */
export function SpecimenLoupe({
  zoom = 2.4,
  size = 150,
  className,
  ...props
}: React.ComponentProps<typeof Specimen> & { zoom?: number; size?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ x: number; y: number; w: number } | null>(null);

  function move(e: PointerEvent<HTMLDivElement>) {
    if (e.pointerType !== "mouse" || !ref.current) return;
    const r = ref.current.getBoundingClientRect();
    setPos({ x: e.clientX - r.left, y: e.clientY - r.top, w: r.width });
  }

  return (
    <div
      ref={ref}
      onPointerMove={move}
      onPointerLeave={() => setPos(null)}
      className={cn("relative", pos && "cursor-none", className)}
    >
      <Specimen {...props} />
      {pos && (
        <div
          aria-hidden
          className="pointer-events-none absolute overflow-hidden rounded-full border border-ink bg-paper"
          style={{ width: size, height: size, left: pos.x - size / 2, top: pos.y - size / 2 }}
        >
          <div
            style={{
              width: pos.w * zoom,
              transform: `translate(${-pos.x * zoom + size / 2}px, ${-pos.y * zoom + size / 2}px)`,
            }}
          >
            <Specimen {...props} animate={false} annotated={false} title="" />
          </div>
          {/* retícula de la lupa */}
          <span className="absolute left-1/2 top-1/2 h-3 w-px -translate-x-1/2 -translate-y-1/2 bg-oxide" />
          <span className="absolute left-1/2 top-1/2 h-px w-3 -translate-x-1/2 -translate-y-1/2 bg-oxide" />
        </div>
      )}
    </div>
  );
}
