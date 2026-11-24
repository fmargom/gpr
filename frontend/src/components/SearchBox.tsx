"use client";

import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { useId, useState } from "react";
import { cn } from "@/components/ui";

/** Buscador del explorador (SCRUM-143). Envía a /explorar?q= conservando los filtros de `keep`. */
export function SearchBox({
  initialQuery = "",
  size = "lg",
  autoFocus = false,
  prefix = "Buscar grupos",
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

  return (
    <form role="search" onSubmit={submit} className="w-full" noValidate>
      <label htmlFor={id} className={cn("sr-only")}>
        {prefix}
      </label>
      <div
        className={cn(
          "flex items-center gap-2 rounded-xl border border-rule-strong bg-paper pl-4 pr-1.5 shadow-[var(--shadow-card)] transition-colors focus-within:border-ink-subtle",
          size === "lg" ? "h-14" : "h-11",
        )}
      >
        <Search aria-hidden className="size-5 shrink-0 text-ink-subtle" />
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
          placeholder="Busca un tema, técnica o área: visión por computador, agua, cáncer…"
          aria-invalid={tooShort}
          aria-describedby={hintId}
          className={cn(
            "h-full w-full min-w-0 bg-transparent text-ink outline-none placeholder:text-ink-subtle focus-visible:outline-none [&::-webkit-search-cancel-button]:hidden",
            size === "lg" ? "text-base" : "text-sm",
          )}
        />
        <button
          type="submit"
          disabled={trimmed.length < 2}
          aria-label="Buscar"
          className={cn(
            "inline-flex shrink-0 items-center justify-center rounded-lg bg-ink px-4 text-sm font-medium text-paper transition-opacity hover:bg-minium-ink disabled:opacity-30",
            size === "lg" ? "h-10" : "h-8",
          )}
        >
          Buscar
        </button>
      </div>
      <p id={hintId} className={cn("mt-2 text-xs", tooShort ? "text-oxide" : "text-ink-subtle")}>
        {tooShort ? "Escribe al menos 2 caracteres" : "Busca en grupos, líneas de investigación y palabras clave"}
      </p>
    </form>
  );
}
