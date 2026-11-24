import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "./cn";

type Variant = "primary" | "ink" | "quiet";
type Size = "sm" | "md" | "lg";

const base =
  "group/btn relative inline-flex items-center justify-center gap-2 font-sans font-medium " +
  "transition-[background-color,color,border-color] duration-200 ease-[var(--ease-ink)] " +
  "disabled:pointer-events-none disabled:opacity-45 select-none";

const variants: Record<Variant, string> = {
  // Minio sólido (naranja de rúbrica): la ÚNICA acción principal por vista.
  primary: "bg-minium text-paper hover:bg-minium-ink rounded-lg shadow-[var(--shadow-card)]",
  // Contorno a tinta: acciones secundarias.
  ink: "border border-rule bg-paper text-ink hover:bg-paper-deep hover:border-rule-strong rounded-lg shadow-[var(--shadow-card)]",
  // Enlace editorial con filete que crece.
  quiet: "text-prussian px-0! hover:underline underline-offset-4",
};

const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-sm",
  lg: "h-12 px-6 text-[0.9375rem]",
};

type Common = { variant?: Variant; size?: Size; arrow?: boolean; children: ReactNode };

function Inner({ arrow, children }: { arrow?: boolean; children: ReactNode }) {
  return (
    <>
      <span className="inline-flex items-center gap-2">{children}</span>
      {arrow && (
        <svg
          aria-hidden
          viewBox="0 0 16 16"
          className="size-4 transition-transform duration-200 group-hover/btn:translate-x-0.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M3 8h10M9 4l4 4-4 4" />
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
