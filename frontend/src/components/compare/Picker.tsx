"use client";

import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "@/components/ui";
import { searchGroups } from "@/lib/api";
import { UNIVERSITIES } from "@/lib/labels";
import type { CompareKind, CompareSelection, UniversitySummary } from "@/types/domain";
import { fetchUniversities, KIND_LABEL } from "./api";

const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/**
 * Selector con autocompletado (patrón combobox ARIA 1.2). Grupos: GET /search con espera de 250 ms;
 * universidades: GET /universities filtrado en cliente (respaldo: catálogo del MVP).
 */
export function Picker({
  kind,
  selected,
  disabled,
  onPick,
}: {
  kind: CompareKind;
  selected: CompareSelection[];
  disabled: boolean;
  onPick: (s: CompareSelection) => void;
}) {
  const id = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [groups, setGroups] = useState<CompareSelection[]>([]);
  const [loading, setLoading] = useState(false);
  const [unis, setUnis] = useState<CompareSelection[]>(
    UNIVERSITIES.map((u) => ({ id: u.code, name: u.name, hint: u.city })),
  );

  useEffect(() => {
    const ctrl = new AbortController();
    fetchUniversities(ctrl.signal)
      .then((list: UniversitySummary[]) =>
        setUnis(list.map((u) => ({ id: u.code, name: u.name, hint: `${u.city} · ${u.groups} grupos` }))),
      )
      .catch(() => {});
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    if (kind !== "group" || q.trim().length < 2) {
      setGroups([]);
      return;
    }
    const ctrl = new AbortController();
    setLoading(true);
    const t = setTimeout(() => {
      searchGroups({ q: q.trim(), limit: 8, mode: "lexical" }, ctrl.signal)
        .then((r) =>
          setGroups(
            r.results.map((g) => ({
              id: String(g.group_id),
              name: g.group_name,
              hint: `${g.university_code}${g.acronym ? ` · ${g.acronym}` : ""}`,
            })),
          ),
        )
        .catch(() => setGroups([]))
        .finally(() => !ctrl.signal.aborted && setLoading(false));
    }, 250);
    return () => {
      clearTimeout(t);
      ctrl.abort();
    };
  }, [q, kind]);

  const taken = useMemo(() => new Set(selected.map((s) => s.id.toUpperCase())), [selected]);
  const options = useMemo(() => {
    const base =
      kind === "university"
        ? unis.filter((u) => !q.trim() || fold(`${u.id} ${u.name} ${u.hint}`).includes(fold(q.trim())))
        : groups;
    return base.filter((o) => !taken.has(o.id.toUpperCase()));
  }, [kind, unis, groups, q, taken]);

  function pick(o: CompareSelection) {
    onPick(o);
    setQ("");
    setActive(0);
    inputRef.current?.focus();
  }

  function onKey(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, options.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && open && options[active]) {
      e.preventDefault();
      pick(options[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  const listId = `${id}-lista`;
  const showList = open && !disabled && (options.length > 0 || (kind === "group" && q.trim().length >= 2));
  const placeholder = disabled
    ? "Máximo de cuatro en la mesa"
    : kind === "group"
      ? "Nombre, siglas o tema del grupo…"
      : "Código o nombre de la universidad…";

  return (
    <div className="relative">
      <label htmlFor={`${id}-input`} className="text-sm text-ink-subtle">
        Añadir {KIND_LABEL[kind].one} · {selected.length}/4
      </label>
      <input
        ref={inputRef}
        id={`${id}-input`}
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList && options[active] ? `${id}-op-${active}` : undefined}
        autoComplete="off"
        disabled={disabled}
        value={q}
        placeholder={placeholder}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
          setActive(0);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKey}
        className="mt-2 block h-11 w-full rounded-xl border border-rule-strong bg-paper px-4 text-sm text-ink shadow-[var(--shadow-card)] outline-none placeholder:text-ink-subtle focus-visible:border-ink-subtle focus-visible:outline-none disabled:opacity-50"
      />
      {showList && (
        <ul
          id={listId}
          role="listbox"
          aria-label={`Sugerencias de ${KIND_LABEL[kind].many}`}
          className="absolute inset-x-0 top-full z-20 mt-1 max-h-80 overflow-auto rounded-xl border border-rule bg-paper shadow-[var(--shadow-pop)]"
        >
          {options.length === 0 && (
            <li className="px-4 py-3 text-sm text-ink-muted" role="option" aria-selected={false} aria-disabled>
              {loading ? "Buscando…" : "Sin coincidencias"}
            </li>
          )}
          {options.map((o, i) => (
            <li
              key={o.id}
              id={`${id}-op-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => pick(o)}
              onMouseEnter={() => setActive(i)}
              className={cn(
                "flex cursor-pointer items-baseline justify-between gap-4 border-b border-rule px-4 py-3 last:border-b-0",
                i === active && "bg-prussian-wash",
              )}
            >
              <span className="text-ink">{o.name}</span>
              {o.hint && <span className="shrink-0 text-xs text-ink-subtle">{o.hint}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
