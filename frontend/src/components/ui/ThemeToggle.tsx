"use client";

import { Moon, Sun } from "lucide-react";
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
      aria-label={dark ? "Cambiar a tema claro" : "Cambiar a tema oscuro"}
      title={dark ? "Tema claro" : "Tema oscuro"}
      className={cn(
        "inline-flex size-9 items-center justify-center rounded-lg text-ink-subtle transition-colors hover:bg-paper-edge hover:text-ink",
        className,
      )}
    >
      {dark ? <Sun className="size-[18px]" /> : <Moon className="size-[18px]" />}
    </button>
  );
}
