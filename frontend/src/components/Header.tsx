"use client";

import { Menu, MessageSquare, PanelLeftClose, PanelLeftOpen, SquarePen, Trash2, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { cn, ThemeToggle } from "@/components/ui";
import { deleteConversation, HISTORY_EVENT, listConversations } from "@/lib/conversations";
import { Mark, NAV, Wordmark } from "./Brand";

// SCRUM-142: barra lateral de la aplicación (estilo asistente): nueva conversación, navegación e historial.
// En escritorio es fija y plegable; en móvil se abre como panel desde la barra superior.

type Item = { id: string; title: string; updatedAt: number };

/** Enlace a una conversación nueva: la marca de tiempo obliga a empezar de cero aunque ya estés en el asistente. */
function newChatHref() {
  return `/?n=${Date.now().toString(36)}`;
}

/** Enlace «nueva conversación»: href estable para el servidor y marca de tiempo al pulsar. */
function NewChatLink(props: Omit<React.ComponentProps<typeof Link>, "href" | "onClick">) {
  const router = useRouter();
  return (
    <Link
      {...props}
      href="/"
      onClick={(e) => {
        e.preventDefault();
        router.push(newChatHref());
      }}
    />
  );
}

export function Header() {
  const [open, setOpen] = useState(false); // panel móvil
  const [collapsed, setCollapsed] = useState(false); // escritorio
  const pathname = usePathname();

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    try {
      setCollapsed(localStorage.getItem("investigaes-sidebar") === "collapsed");
    } catch {
      /* sin almacenamiento */
    }
  }, []);
  function toggleCollapsed() {
    setCollapsed((c) => {
      try {
        localStorage.setItem("investigaes-sidebar", c ? "open" : "collapsed");
      } catch {
        /* ignorado */
      }
      return !c;
    });
  }

  return (
    <>
      {/* Barra superior móvil */}
      <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-rule bg-paper/90 px-3 backdrop-blur lg:hidden">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Abrir menú"
          className="inline-flex size-9 items-center justify-center rounded-lg text-ink-muted hover:bg-paper-deep hover:text-ink"
        >
          <Menu className="size-5" />
        </button>
        <Link href="/" className="flex items-center gap-2" aria-label="InvestigaES, inicio">
          <Mark className="size-6" />
          <Wordmark className="text-[0.9375rem]" />
        </Link>
        <NewChatLink
          aria-label="Nueva conversación"
          className="inline-flex size-9 items-center justify-center rounded-lg text-ink-muted hover:bg-paper-deep hover:text-ink"
        >
          <SquarePen className="size-5" />
        </NewChatLink>
      </header>

      {/* Panel móvil */}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menú">
          <button type="button" aria-label="Cerrar menú" className="absolute inset-0 bg-ink/30" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-[min(20rem,85vw)] flex-col border-r border-rule bg-paper-deep">
            <div className="flex h-14 items-center justify-between px-3">
              <Link href="/" className="flex items-center gap-2 px-1">
                <Mark className="size-6" />
                <Wordmark className="text-[0.9375rem]" />
              </Link>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Cerrar menú"
                className="inline-flex size-9 items-center justify-center rounded-lg text-ink-muted hover:bg-paper-edge hover:text-ink"
              >
                <X className="size-5" />
              </button>
            </div>
            <SidebarBody />
          </aside>
        </div>
      )}

      {/* Barra lateral de escritorio */}
      <aside
        className={cn(
          "sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-rule bg-paper-deep transition-[width] duration-200 lg:flex",
          collapsed ? "w-16" : "w-64",
        )}
      >
        <div className={cn("flex h-14 items-center", collapsed ? "justify-center" : "justify-between pl-4 pr-2")}>
          {!collapsed && (
            <Link href="/" className="flex items-center gap-2" aria-label="InvestigaES, inicio">
              <Mark className="size-6" />
              <Wordmark className="text-[0.9375rem]" />
            </Link>
          )}
          <button
            type="button"
            onClick={toggleCollapsed}
            aria-label={collapsed ? "Expandir barra lateral" : "Plegar barra lateral"}
            title={collapsed ? "Expandir" : "Plegar"}
            className="inline-flex size-9 items-center justify-center rounded-lg text-ink-subtle hover:bg-paper-edge hover:text-ink"
          >
            {collapsed ? <PanelLeftOpen className="size-[18px]" /> : <PanelLeftClose className="size-[18px]" />}
          </button>
        </div>
        <SidebarBody collapsed={collapsed} />
      </aside>
    </>
  );
}

function SidebarBody({ collapsed = false }: { collapsed?: boolean }) {
  const pathname = usePathname();
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`));
  const itemCls = (on: boolean) =>
    cn(
      "flex h-9 items-center gap-3 rounded-lg text-sm transition-colors",
      collapsed ? "justify-center px-0" : "px-2.5",
      on ? "bg-paper-edge font-medium text-ink" : "text-ink-muted hover:bg-paper-edge/70 hover:text-ink",
    );

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="px-2">
        <NewChatLink
          title="Nueva conversación"
          className={cn(
            "flex h-9 items-center gap-3 rounded-lg border border-rule bg-paper text-sm font-medium text-ink shadow-[var(--shadow-card)] transition-colors hover:border-rule-strong",
            collapsed ? "justify-center" : "px-2.5",
          )}
        >
          <SquarePen className="size-4 shrink-0" />
          {!collapsed && "Nueva conversación"}
        </NewChatLink>
      </div>

      <nav aria-label="Principal" className="mt-4 px-2">
        <ul className="space-y-0.5">
          {NAV.map(({ href, label, icon: Icon }) => {
            const on = isActive(href);
            return (
              <li key={href}>
                <Link href={href} aria-current={on ? "page" : undefined} title={collapsed ? label : undefined} className={itemCls(on)}>
                  <Icon className="size-4 shrink-0" />
                  {!collapsed && label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      {!collapsed && (
        <Suspense fallback={<div className="flex-1" />}>
          <History />
        </Suspense>
      )}
      {collapsed && <div className="flex-1" />}

      <div className={cn("border-t border-rule p-2", collapsed && "flex justify-center")}>
        <div className={cn("flex items-center", collapsed ? "flex-col gap-2" : "justify-between gap-2")}>
          {!collapsed && (
            <Link href="/creditos" className="px-2 text-xs text-ink-subtle hover:text-ink">
              Fuentes y créditos
            </Link>
          )}
          <ThemeToggle />
        </div>
      </div>
    </div>
  );
}

function History() {
  const [items, setItems] = useState<Item[]>([]);
  const params = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();
  const current = pathname === "/" ? params.get("c") : null;

  useEffect(() => {
    const load = () => setItems(listConversations());
    load();
    window.addEventListener(HISTORY_EVENT, load);
    window.addEventListener("storage", load);
    return () => {
      window.removeEventListener(HISTORY_EVENT, load);
      window.removeEventListener("storage", load);
    };
  }, []);

  return (
    <div className="mt-6 flex min-h-0 flex-1 flex-col">
      <p className="px-4 pb-1.5 text-xs font-medium text-ink-subtle">Conversaciones</p>
      {items.length === 0 ? (
        <p className="px-4 text-xs leading-relaxed text-ink-subtle">Aquí aparecerán tus conversaciones con el asistente.</p>
      ) : (
        <ul className="min-h-0 flex-1 space-y-0.5 overflow-y-auto px-2 pb-2 [scrollbar-width:thin]">
          {items.map((c) => (
            <li key={c.id} className="group/h relative">
              <Link
                href={`/?c=${c.id}`}
                aria-current={current === c.id ? "page" : undefined}
                className={cn(
                  "flex h-8 items-center gap-2 rounded-lg pr-8 pl-2.5 text-sm transition-colors",
                  current === c.id ? "bg-paper-edge text-ink" : "text-ink-muted hover:bg-paper-edge/70 hover:text-ink",
                )}
              >
                <MessageSquare className="size-3.5 shrink-0 opacity-60" />
                <span className="truncate">{c.title}</span>
              </Link>
              <button
                type="button"
                aria-label={`Borrar «${c.title}»`}
                onClick={() => {
                  deleteConversation(c.id);
                  if (current === c.id) router.push(newChatHref());
                }}
                className="absolute top-1/2 right-1 hidden size-6 -translate-y-1/2 items-center justify-center rounded-md text-ink-subtle hover:bg-paper hover:text-oxide group-hover/h:inline-flex focus-visible:inline-flex"
              >
                <Trash2 className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
