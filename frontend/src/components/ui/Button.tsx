import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "./cn";

type Variant = "primary" | "ink" | "quiet";
type Size = "sm" | "md" | "lg";

const base =
  "group/btn relative inline-flex items-center justify-center gap-3 font-sans font-medium tracking-tight " +
  "transition-[background-color,color,border-color] duration-200 ease-[var(--ease-ink)] " +
  "disabled:pointer-events-none disabled:opacity-45 select-none";

const variants: Record<Variant, string> = {
  // Minio sólido (naranja de rúbrica): la ÚNICA acción principal por vista.
  primary: "bg-minium text-paper hover:bg-minium-ink rounded-[var(--radius-plate)]",
  // Contorno a tinta: acciones secundarias.
  ink: "border border-ink text-ink hover:bg-ink hover:text-paper rounded-[var(--radius-plate)]",
  // Enlace editorial con filete que crece.
  quiet: "text-ink px-0! after:absolute after:inset-x-0 after:-bottom-0.5 after:h-px after:origin-left after:scale-x-100 after:bg-current hover:after:scale-x-0 after:transition-transform after:duration-300",
};

const sizes: Record<Size, string> = {
  sm: "h-9 px-3.5 text-sm",
  md: "h-11 px-5 text-[0.9375rem]",
  lg: "h-14 px-7 text-base",
};

type Common = { variant?: Variant; size?: Size; arrow?: boolean; children: ReactNode };

function Inner({ arrow, children }: { arrow?: boolean; children: ReactNode }) {
  return (
    <>
      <span>{children}</span>
      {arrow && (
        <svg
          aria-hidden
          viewBox="0 0 24 12"
          className="h-3 w-6 transition-transform duration-300 ease-[var(--ease-leaf)] group-hover/btn:translate-x-1"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.25"
        >
          <path d="M0 6h22M17 1l5 5-5 5" />
        </svg>
      )}
    </>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  arrow,
  className,
  children,
  ...rest
}: Common & Omit<ComponentProps<"button">, "children">) {
  return (
    <button className={cn(base, variants[variant], sizes[size], className)} {...rest}>
      <Inner arrow={arrow}>{children}</Inner>
    </button>
  );
}

export function ButtonLink({
  variant = "primary",
  size = "md",
  arrow,
  className,
  children,
  ...rest
}: Common & Omit<ComponentProps<typeof Link>, "children">) {
  return (
    <Link className={cn(base, variants[variant], sizes[size], className)} {...rest}>
      <Inner arrow={arrow}>{children}</Inner>
    </Link>
  );
}
