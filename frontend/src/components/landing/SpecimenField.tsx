"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { useReducedMotion } from "framer-motion";
import { catalogCode, cn, Germinating, PhraseSearch, Specimen } from "@/components/ui";
import { searchGroups } from "@/lib/api";
import type { FieldSpecimen } from "@/lib/landing";
import { normalize } from "@/lib/text";

const STOP = new Set(["sobre", "para", "como", "entre", "desde", "hacia", "quiero", "investigar", "con", "los", "las", "del"]);

/** Palabras significativas de la consulta (≥ 3 letras, sin vacías), normalizadas y con raíz corta. */
function terms(q: string): string[] {
  return normalize(q)
    .split(/[^a-z0-9]+/)
    .filter((w) => w.length >= 3 && !STOP.has(w))
    .map((w) => (w.length > 6 ? w.slice(0, w.length - 2) : w));
}

/**
 * Portada: buscador-frase + campo de especímenes reales. Al escribir, los grupos afines "florecen"
 * (coincidencia local inmediata con nombre, área y líneas, ampliada con /search) y el resto se desvanece.
 * Con ratón, los tallos se inclinan levemente hacia el puntero, como hacia la luz.
 */
export function SpecimenField({ specimens, suggestions }: { specimens: FieldSpecimen[] | null; suggestions: string[] }) {
  const router = useRouter();
  const reduce = useReducedMotion();
  const [query, setQuery] = useState("");
  const [remote, setRemote] = useState<Set<number>>(new Set());
  const fieldRef = useRef<HTMLUListElement>(null);

  const t = useMemo(() => terms(query), [query]);
  const active = t.length > 0;
  const affine = useMemo(() => {
    const s = new Set<number>(remote);
    if (specimens && active) for (const sp of specimens) if (t.some((w) => sp.haystack.includes(w))) s.add(sp.id);
    return s;
  }, [specimens, t, active, remote]);
  const matches = specimens?.filter((s) => affine.has(s.id)).length ?? 0;

  // Ampliación semántica/léxica con /search (debounce, cancelable). Si la API duerme, basta lo local.
  useEffect(() => {
    setRemote(new Set());
    if (!specimens || query.trim().length < 3) return;
    const ctl = new AbortController();
    const id = window.setTimeout(() => {
      searchGroups({ q: query.trim(), mode: "lexical", limit: 100 }, ctl.signal)
        .then((r) => setRemote(new Set(r.results.map((x) => x.group_id))))
        .catch(() => {});
    }, 450);
    return () => {
      window.clearTimeout(id);
      ctl.abort();
    };
  }, [query, specimens]);

  // Tropismo: cada tallo se inclina ≤ 3° hacia el puntero. Estilos directos en rAF, sin re-render.
  useEffect(() => {
    const field = fieldRef.current;
    if (!field || reduce) return;
    let frame = 0;
    const items = () => Array.from(field.querySelectorAll<HTMLElement>("[data-stem]"));
    function move(e: PointerEvent) {
      if (e.pointerType !== "mouse") return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        for (const el of items()) {
          const r = el.getBoundingClientRect();
          const dx = e.clientX - (r.left + r.width / 2);
          const dy = e.clientY - (r.top + r.height / 2);
          const pull = Math.max(0, 1 - Math.hypot(dx, dy) / 520);
          el.style.setProperty("--lean", `${(Math.max(-1, Math.min(1, dx / 260)) * 3 * pull).toFixed(2)}deg`);
        }
      });
    }
    function leave() {
      cancelAnimationFrame(frame);
      for (const el of items()) el.style.setProperty("--lean", "0deg");
    }
    window.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerleave", leave);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", move);
      document.removeEventListener("pointerleave", leave);
    };
  }, [reduce, specimens]);

  return (
    <>
      <div className="max-w-[60rem]">
        <PhraseSearch
          suggestions={suggestions}
          onValueChange={setQuery}
          onSubmit={(q) => router.push(`/explorar?${new URLSearchParams({ q })}`)}
        />
        <p className="mt-6 text-[0.9375rem] text-ink-muted">
          ¿Prefieres contarlo con tus palabras?{" "}
          <Link
            href={query.trim() ? `/chat?${new URLSearchParams({ q: query.trim() })}` : "/chat"}
            className="text-ink underline decoration-chlorophyll decoration-1 underline-offset-4 transition-colors hover:text-chlorophyll"
          >
            Habla con el asistente
          </Link>
          .
        </p>
      </div>

      <div className="mt-16 sm:mt-20">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 border-b border-ink pb-2">
          <p className="folio text-ink">Lám. I · Campo de especímenes</p>
          <p className="folio tabular text-ink-subtle" aria-live="polite" aria-atomic="true">
            {!specimens
              ? "Herbario en preparación"
              : active
                ? matches
                  ? `${matches} de ${specimens.length} afines a «${query.trim()}»`
                  : `Ninguno de estos ${specimens.length} — búscalo en todo el herbario`
                : `${specimens.length} grupos reales · pasa el cursor`}
          </p>
        </div>

        {specimens ? (
          <ul ref={fieldRef} className="grid grid-cols-3 gap-x-2 sm:grid-cols-4 lg:grid-cols-6" aria-label="Grupos destacados">
            {specimens.map((s, i) => {
              const lit = !active || affine.has(s.id);
              const code = catalogCode(s.university, s.area ?? s.name, s.id);
              return (
                <li
                  key={s.id}
                  className={cn(
                    "transition-[opacity,transform] duration-500 ease-[var(--ease-leaf)]",
                    i >= 9 && "hidden lg:block",
                    i >= 6 && i < 9 && "hidden sm:block",
                    !lit && "opacity-[0.16]",
                    active && lit && "-translate-y-1",
                  )}
                >
                  <Link
                    href={`/grupos/${s.id}`}
                    tabIndex={lit ? 0 : -1}
                    aria-hidden={!lit || undefined}
                    className="group/sp block pt-4 pb-3"
                  >
                    <div
                      data-stem
                      className="origin-bottom transition-transform duration-700 ease-[var(--ease-leaf)] [transform:rotate(var(--lean,0deg))]"
                    >
                      <Specimen
                        data={{ id: s.id, lines: s.lines, researchers: s.researchers, publications: s.publications, active: true }}
                        title={`${s.name}: ${s.lines} líneas, ${s.researchers} investigadores, ${s.publications} publicaciones`}
                        className="mx-auto max-w-[9.5rem]"
                      />
                    </div>
                    <p className="folio tabular mt-1 truncate text-center text-ink-subtle">{code}</p>
                    <p
                      className={cn(
                        "mt-1 line-clamp-2 min-h-[2.5em] text-center font-display text-[0.9375rem] leading-tight italic text-ink-muted transition-colors duration-200 group-hover/sp:text-ink [font-variation-settings:'opsz'_24]",
                        active && lit && "text-chlorophyll group-hover/sp:text-chlorophyll-ink",
                      )}
                    >
                      {s.name}
                    </p>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : (
          <div role="status" className="grid grid-cols-3 gap-x-2 sm:grid-cols-6">
            <span className="sr-only">Los especímenes no están disponibles ahora mismo; la búsqueda sigue funcionando.</span>
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} aria-hidden className={cn("flex flex-col items-center gap-3 pt-8 pb-4", i >= 3 && "hidden sm:flex")}>
                <svg viewBox="0 0 40 72" className="h-24 w-12 text-ink-subtle" fill="none" stroke="currentColor" strokeWidth="1">
                  <path d="M20 70V26" />
                  <path d="M20 40c-9-1-13-8-13-15 8 0 13 6 13 15Z" className="[animation:germinate_2.4s_infinite]" />
                  <path d="M20 32c7-1 11-7 11-13-7 0-11 5-11 13Z" className="[animation:germinate_2.4s_.6s_infinite]" />
                  <path d="M6 70h28" strokeDasharray="2 3" />
                </svg>
                <Germinating className="h-2.5 w-16" />
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
