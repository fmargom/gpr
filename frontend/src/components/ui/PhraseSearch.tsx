"use client";

import { useId, useState, type FormEvent } from "react";
import { cn } from "./cn";

/**
 * Buscador-frase: "Quiero investigar sobre ____". El input es parte de la oración,
 * en serif grande, subrayado a tinta que se vuelve clorofila al enfocar.
 * Las sugerencias rellenan la frase al pulsarlas.
 */
export function PhraseSearch({
  prefix = "Quiero investigar sobre",
  placeholder = "biomateriales para regenerar hueso",
  suggestions = [],
  defaultValue = "",
  onSubmit,
  onValueChange,
  action,
  name = "q",
  className,
}: {
  prefix?: string;
  placeholder?: string;
  suggestions?: string[];
  defaultValue?: string;
  onSubmit?: (value: string) => void;
  /** Se llama en cada cambio del texto (p. ej. para filtrar en vivo). */
  onValueChange?: (value: string) => void;
  /** Si no hay onSubmit, el formulario hace GET a esta ruta. */
  action?: string;
  name?: string;
  className?: string;
}) {
  const [value, setValue] = useState(defaultValue);
  const id = useId();

  function update(v: string) {
    setValue(v);
    onValueChange?.(v);
  }

  function submit(e: FormEvent) {
    if (!onSubmit) return;
    e.preventDefault();
    if (value.trim()) onSubmit(value.trim());
  }

  return (
    <form role="search" action={action} onSubmit={submit} className={cn("w-full", className)}>
      <label
        htmlFor={id}
        className="block font-display text-[clamp(1.75rem,1.1rem+2.8vw,3.25rem)] leading-[1.08] font-light tracking-[-0.015em] text-ink [font-variation-settings:'opsz'_144]"
      >
        {prefix}
      </label>
      <div className="group/ps relative mt-1 flex items-end gap-4">
        <input
          id={id}
          name={name}
          value={value}
          onChange={(e) => update(e.target.value)}
          placeholder={placeholder}
          autoComplete="off"
          className="peer w-full min-w-0 bg-transparent pb-2 font-display text-[clamp(1.75rem,1.1rem+2.8vw,3.25rem)] leading-[1.08] font-light italic tracking-[-0.015em] text-chlorophyll placeholder:text-ink-subtle/70 focus:outline-none focus-visible:shadow-none focus-visible:outline-none [font-variation-settings:'opsz'_144]"
        />
        <button
          type="submit"
          aria-label="Buscar"
          className="mb-3 grid size-12 shrink-0 place-items-center rounded-full border border-ink text-ink transition-colors hover:bg-ink hover:text-paper"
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
      {suggestions.length > 0 && (
        <div className="mt-5 flex flex-wrap items-center gap-x-1 gap-y-2">
          <span className="folio mr-2 text-ink-subtle">p. ej.</span>
          {suggestions.map((s, i) => (
            <button
              key={s}
              type="button"
              onClick={() => update(s)}
              className="text-[0.9375rem] text-ink-muted underline decoration-rule underline-offset-4 transition-colors hover:text-ink hover:decoration-chlorophyll"
            >
              {s}
              {i < suggestions.length - 1 && <span className="text-ink-subtle no-underline">,&nbsp;</span>}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}
