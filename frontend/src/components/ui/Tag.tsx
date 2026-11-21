import type { ComponentProps } from "react";
import { cn } from "./cn";

type Tone = "ink" | "chlorophyll" | "oxide" | "outline";

const tones: Record<Tone, string> = {
  ink: "bg-ink text-paper",
  chlorophyll: "bg-chlorophyll-wash text-chlorophyll-ink",
  oxide: "bg-oxide-wash text-oxide",
  outline: "border border-rule text-ink-muted",
};

/** Etiqueta mono en mayúsculas. Para ODS, áreas, estado ("abierta", "dato no oficial"). */
export function Tag({ tone = "outline", className, ...rest }: { tone?: Tone } & ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "folio inline-flex h-6 items-center gap-1.5 rounded-[1px] px-2 leading-none whitespace-nowrap",
        tones[tone],
        className,
      )}
      {...rest}
    />
  );
}

export const Badge = Tag;
