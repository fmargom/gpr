"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn, ThemeToggle } from "@/components/ui";
import { Mark, NAV } from "./Brand";

// SCRUM-115: cabecera Herbario.

export function Header() {
  const pathname = usePathname();
  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  return (
    <header className="sticky top-0 z-40 border-b border-ink bg-paper">
      <div className="mx-auto flex h-16 max-w-[88rem] items-center justify-between gap-6 px-4 sm:px-8">
        <Link href="/" className="group/logo flex items-center gap-3 text-ink" aria-label="GPR, inicio">
          <Mark className="h-8 w-6 transition-transform duration-500 ease-[var(--ease-leaf)] group-hover/logo:-rotate-3" />
          <span className="flex items-baseline gap-3">
            <span className="font-display text-2xl leading-none font-light tracking-[-0.02em] [font-variation-settings:'opsz'_72,'SOFT'_50]">
              GPR
            </span>
            <span className="folio hidden text-ink-subtle md:inline">Herbario de la investigación</span>
          </span>
        </Link>

        <nav aria-label="Principal" className="hidden md:block">
          <NavList isActive={isActive} />
        </nav>

        <ThemeToggle />
      </div>
      {/* Móvil: la navegación baja a una segunda franja desplazable, sin menú oculto. */}
      <nav aria-label="Principal (móvil)" className="border-t border-rule md:hidden">
        <div className="mx-auto overflow-x-auto px-4 [scrollbar-width:none]">
          <NavList isActive={isActive} compact />
        </div>
      </nav>
    </header>
  );
}

function NavList({ isActive, compact }: { isActive: (href: string) => boolean; compact?: boolean }) {
  return (
    <ul className={cn("flex items-center", compact ? "h-11 gap-5" : "gap-7")}>
      {NAV.map((item) => {
        const on = isActive(item.href);
        return (
          <li key={item.href} className="shrink-0">
            <Link
              href={item.href}
              aria-current={on ? "page" : undefined}
              className={cn(
                "group/nav relative inline-flex items-baseline gap-1.5 py-2 text-[0.9375rem] transition-colors duration-200",
                on ? "text-chlorophyll" : "text-ink-muted hover:text-ink",
              )}
            >
              <span aria-hidden className="tabular font-mono text-[0.625rem] tracking-wider text-ink-subtle">
                {item.n}
              </span>
              {item.label}
              <span
                aria-hidden
                className={cn(
                  "absolute inset-x-0 bottom-0.5 h-px origin-left bg-current transition-transform duration-300 ease-[var(--ease-leaf)]",
                  on ? "scale-x-100" : "scale-x-0 group-hover/nav:scale-x-100",
                )}
              />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
