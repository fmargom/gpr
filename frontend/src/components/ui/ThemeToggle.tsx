"use client";

import { useEffect, useState } from "react";
import { cn } from "./cn";
import { THEME_KEY as KEY } from "./theme";


type Theme = "light" | "dark";

/**
 * Interruptor día / lámpara. Un sol de tinta que se convierte en la pantalla de una lámpara.
 * Botón con aria-pressed; el texto visible cambia ("Día" / "Lámpara").
 */
export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  }, []);

  function toggle() {
    const next: Theme = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* modo privado: el tema dura la sesión */
    }
    setTheme(next);
  }

  const dark = theme === "dark";
  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={dark}
      aria-label="Modo lámpara"
      className={cn(
        "folio inline-flex h-9 items-center gap-2 rounded-full border border-rule px-3 text-ink-muted transition-colors hover:border-ink hover:text-ink",
        className,
      )}
    >
      <svg aria-hidden viewBox="0 0 20 20" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.2">
        {dark ? (
          <>
            <path d="M6 3h8l3 7H3l3-7Z" />
            <path d="M10 10v6M7 17h6" />
          </>
        ) : (
          <>
            <circle cx="10" cy="10" r="3.5" />
            <path d="M10 1.5v2.5M10 16v2.5M1.5 10H4M16 10h2.5M4 4l1.7 1.7M14.3 14.3 16 16M4 16l1.7-1.7M14.3 5.7 16 4" />
          </>
        )}
      </svg>
      <span suppressHydrationWarning>{theme === null ? "Tema" : dark ? "Lámpara" : "Día"}</span>
    </button>
  );
}
