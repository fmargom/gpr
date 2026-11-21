"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { cn } from "@/components/ui";

/**
 * Buscador del herbario (SCRUM-117). Frase en Fraunces: «Busco en la colección ___».
 * Envía al explorador con ?q= conservando los filtros que se le pasen en `keep`.
 */
export function SearchBox({
  initialQuery = "",
  size = "lg",
  autoFocus = false,
  prefix = "Busco en la colección",
  keep,
}: {
  initialQuery?: string;
  size?: "lg" | "md";
  autoFocus?: boolean;
  prefix?: string;
  /** Parámetros que se conservan al buscar (filtros activos del explorador). */
  keep?: URLSearchParams;
}) {
  const router = useRouter();
  const id = useId();
  const hintId = `${id}-hint`;
  const [q, setQ] = useState(initialQuery);
  const trimmed = q.trim();
  const tooShort = trimmed.length > 0 && trimmed.length < 2;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (trimmed.length < 2) return;
    const next = new URLSearchParams(keep);
    next.set("q", trimmed);
    next.delete("page");
    router.push(`/explorar?${next}`);
  }

  const type =
    size === "lg"
      ? "text-[clamp(2rem,1.2rem+3.4vw,4rem)] leading-[1.04]"
      : "text-[clamp(1.75rem,1.1rem+2.4vw,3rem)] leading-[1.06]";

  return (
    <form role="search" onSubmit={submit} className="w-full" noValidate>
      <label
        htmlFor={id}
        className={cn("block font-display font-light tracking-[-0.02em] text-ink [font-variation-settings:'opsz'_144]", type)}
      >
        {prefix}
      </label>
      <div className="relative mt-1 flex items-end gap-4">
        <input
          id={id}
          name="q"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={200}
          autoFocus={autoFocus}
          autoComplete="off"
          enterKeyHint="search"
          placeholder="visión por computador"
          aria-invalid={tooShort}
          aria-describedby={hintId}
          className={cn(
            "peer w-full min-w-0 bg-transparent pb-2 font-display font-light italic tracking-[-0.02em] text-chlorophyll",
            "placeholder:text-ink-subtle/70 focus:outline-none focus-visible:shadow-none focus-visible:outline-none",
            "[font-variation-settings:'opsz'_144] [&::-webkit-search-cancel-button]:hidden",
            type,
          )}
        />
        <button
          type="submit"
          disabled={trimmed.length < 2}
          aria-label="Buscar en la colección"
          className="mb-3 grid size-12 shrink-0 place-items-center rounded-full border border-ink text-ink transition-colors duration-200 hover:bg-ink hover:text-paper disabled:border-rule disabled:text-ink-subtle disabled:hover:bg-transparent"
        >
          <svg aria-hidden viewBox="0 0 24 12" className="h-3 w-6" fill="none" stroke="currentColor" strokeWidth="1.25">
            <path d="M0 6h22M17 1l5 5-5 5" />
          </svg>
        </button>
        <span aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-px bg-ink" />
        <span
          aria-hidden
          className="pointer-events-none absolute bottom-0 left-0 h-0.5 w-full origin-left scale-x-0 bg-chlorophyll transition-transform duration-500 ease-[var(--ease-leaf)] peer-focus:scale-x-100"
        />
      </div>
      <p id={hintId} className={cn("folio mt-3", tooShort ? "text-oxide" : "text-ink-subtle")}>
        {tooShort ? "Escribe al menos 2 caracteres" : "Tema, técnica o área · pulsa Intro"}
      </p>
    </form>
  );
}
