"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Button, cn, GerminatingPlate, Section, Tag } from "@/components/ui";
import type { CompareItem, CompareKind, CompareSelection } from "@/types/domain";
import { CompareTable, Conclusion, SdgMatrix, SharedLines, SharedRadar } from "./Analysis";
import { fetchCompare, KIND_LABEL } from "./api";
import { LayerSwatch } from "./LightTable";
import { Picker } from "./Picker";

const MAX = 4;

function parseParams(p: URLSearchParams): { kind: CompareKind; sel: CompareSelection[] } {
  const split = (v: string | null) =>
    [...new Set((v ?? "").split(",").map((s) => s.trim()).filter(Boolean))].slice(0, MAX);
  const unis = split(p.get("u")).map((c) => c.toUpperCase());
  if (unis.length) return { kind: "university", sel: unis.map((id) => ({ id, name: id })) };
  const ids = split(p.get("ids")).filter((s) => /^\d+$/.test(s));
  return { kind: "group", sel: ids.map((id) => ({ id, name: `Grupo ${id}` })) };
}

export function Comparator() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const reduce = useReducedMotion();
  const initial = useMemo(() => parseParams(new URLSearchParams(params.toString())), [params]);
  const [kind, setKind] = useState<CompareKind>(initial.kind);
  const [sel, setSel] = useState<CompareSelection[]>(initial.sel);
  const [items, setItems] = useState<CompareItem[]>([]);
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  const key = sel.map((s) => s.id).join(",");

  // La URL refleja la mesa (enlazable desde ficha, universidades y chat).
  useEffect(() => {
    const qs = new URLSearchParams();
    if (key) qs.set(kind === "group" ? "ids" : "u", key);
    const next = qs.toString() ? `${pathname}?${qs.toString().replace(/%2C/g, ",")}` : pathname;
    router.replace(next, { scroll: false });
  }, [key, kind, pathname, router]);

  useEffect(() => {
    if (sel.length < 2) {
      setItems([]);
      setState("idle");
      return;
    }
    const ctrl = new AbortController();
    setState("loading");
    fetchCompare(key.split(","), ctrl.signal)
      .then((r) => {
        const order = key.split(",");
        const byId = new Map(r.items.map((it) => [String(it.id).toUpperCase(), it]));
        const sorted = order.map((id) => byId.get(id.toUpperCase())).filter((x): x is CompareItem => !!x);
        setItems(sorted);
        setSel((s) => s.map((x) => ({ ...x, name: byId.get(x.id.toUpperCase())?.name ?? x.name })));
        setState("idle");
      })
      .catch((e: Error) => {
        if (ctrl.signal.aborted) return;
        setError(e.message);
        setState("error");
      });
    return () => ctrl.abort();
    // `sel` solo importa por sus ids (key); los nombres se rellenan aquí mismo.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, retry]);

  function switchKind(k: CompareKind) {
    if (k === kind) return;
    setKind(k);
    setSel([]);
  }

  const ready = items.length >= 2 && state !== "error";
  const fade = reduce
    ? {}
    : {
        initial: { opacity: 0, x: -8 },
        animate: { opacity: 1, x: 0 },
        exit: { opacity: 0, x: 8, transition: { duration: 0.2 } },
        transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] as const },
      };

  return (
    <>
      <section aria-label="Selección" className="border-t border-ink pt-6 pb-16">
        <div className="grid gap-8 lg:grid-cols-12">
          <div className="lg:col-span-3">
            <span className="text-sm text-ink-subtle">Qué comparar</span>
            <div role="group" aria-label="Tipo de elemento" className="mt-2 flex w-fit rounded-lg bg-paper-deep p-1">
              {(["group", "university"] as const).map((k) => (
                <button
                  key={k}
                  type="button"
                  aria-pressed={kind === k}
                  onClick={() => switchKind(k)}
                  className={cn(
                    "h-8 rounded-md px-4 text-sm font-medium transition-colors duration-200",
                    kind === k ? "bg-paper text-ink shadow-[var(--shadow-card)]" : "text-ink-subtle hover:text-ink",
                  )}
                >
                  {k === "group" ? "Grupos" : "Universidades"}
                </button>
              ))}
            </div>
          </div>
          <div className="lg:col-span-9">
            <Picker
              kind={kind}
              selected={sel}
              disabled={sel.length >= MAX}
              onPick={(s) => setSel((cur) => (cur.length >= MAX ? cur : [...cur, s]))}
            />
            <ul aria-label="Seleccionados" className="mt-6 flex flex-wrap gap-2">
              <AnimatePresence initial={false}>
                {sel.map((s, i) => (
                  <motion.li key={s.id} layout={!reduce} {...fade}>
                    <span className="inline-flex h-9 items-center gap-2 overflow-hidden rounded-full border border-rule bg-paper pl-3">
                      <LayerSwatch index={i} />
                      <span className="max-w-[26ch] truncate text-sm text-ink">{s.name}</span>
                      <button
                        type="button"
                        onClick={() => setSel((cur) => cur.filter((x) => x.id !== s.id))}
                        aria-label={`Quitar ${s.name}`}
                        className="grid h-full w-9 place-items-center text-ink-subtle transition-colors hover:bg-paper-deep hover:text-ink"
                      >
                        <svg aria-hidden viewBox="0 0 12 12" className="size-3" stroke="currentColor" strokeWidth={1.25}>
                          <path d="M2 2l8 8M10 2l-8 8" />
                        </svg>
                      </button>
                    </span>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
            <p className="sr-only" aria-live="polite">
              {sel.length} {sel.length === 1 ? KIND_LABEL[kind].one : KIND_LABEL[kind].many} seleccionados.
              {state === "loading" ? " Cargando comparación." : ""}
            </p>
          </div>
        </div>
      </section>

      {sel.length < 2 ? (
        <EmptyTable kind={kind} count={sel.length} onExample={(k, s) => { setKind(k); setSel(s); }} />
      ) : state === "error" ? (
        <div className="rounded-xl border border-rule p-6">
          <Tag tone="oxide">No se ha podido comparar</Tag>
          <p className="mt-4 max-w-[60ch] text-ink-muted">{error}</p>
          <Button variant="ink" size="sm" className="mt-6" onClick={() => setRetry((r) => r + 1)}>
            Reintentar
          </Button>
        </div>
      ) : !ready ? (
        <div className="grid gap-6 sm:grid-cols-2" role="status" aria-label="Cargando comparación">
          <GerminatingPlate />
          <GerminatingPlate />
        </div>
      ) : (
        <div className={cn("transition-opacity duration-300", state === "loading" && "opacity-60")}>
          <Section number={2} kicker="Cifras" title="Cifras lado a lado">
            <CompareTable items={items} />
          </Section>
          <Section number={3} kicker="Forma" title="Perfil comparado" intro="Los mismos recuentos, relativos al mayor de la comparación.">
            <SharedRadar items={items} />
          </Section>
          <Section number={4} kicker="Líneas" title="Qué comparten y qué no">
            <SharedLines items={items} kind={kind} />
          </Section>
          <Section number={5} kicker="ODS" title="Objetivos de desarrollo sostenible">
            <SdgMatrix items={items} />
          </Section>
          <Section number={6} kicker="Lectura" title="Conclusión">
            <Conclusion items={items} kind={kind} />
            {kind === "group" && (
              <ul className="mt-10 flex flex-wrap gap-x-8 gap-y-3">
                {items.map((it) => (
                  <li key={it.id}>
                    <Link href={`/grupos/${it.id}`} className="text-ink underline decoration-rule underline-offset-4 hover:decoration-ink">
                      Ficha de {it.name}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      )}
    </>
  );
}

function EmptyTable({
  kind,
  count,
  onExample,
}: {
  kind: CompareKind;
  count: number;
  onExample: (k: CompareKind, s: CompareSelection[]) => void;
}) {
  return (
    <div className="rounded-xl border border-dashed border-rule-strong p-6 sm:p-8">
      <div>
        <h2 className="text-lg font-semibold">Elige al menos dos {KIND_LABEL[kind].many}</h2>
        <p className="mt-1 text-sm text-ink-subtle">{count}/2 seleccionados</p>
        <ol className="mt-4 max-w-[60ch] list-decimal space-y-1.5 pl-5 text-sm text-ink-muted">
          <li>Elige si comparas grupos o universidades.</li>
          <li>Escribe en el buscador y elige de la lista (flechas e Intro).</li>
          <li>Hasta cuatro a la vez; la dirección de la página se puede compartir.</li>
        </ol>
        <Button variant="ink" size="sm" className="mt-5" onClick={() =>
          onExample("university", [{ id: "UPV", name: "UPV" }, { id: "UC3M", name: "UC3M" }])}>
          Probar con UPV y UC3M
        </Button>
      </div>
    </div>
  );
}
