import type { ComponentProps } from "react";
import { cn } from "./cn";

type Tone = "ink" | "prussian" | "oxide" | "outline";

const tones: Record<Tone, string> = {
  ink: "bg-ink text-paper",
  prussian: "bg-prussian-wash text-prussian-ink",
  oxide: "bg-oxide-wash text-oxide",
  outline: "border border-rule bg-paper text-ink-muted",
};

/** Etiqueta (badge). Para ODS, áreas y estados ("abierta", "dato no oficial"). */
export function Tag({ tone = "outline", className, ...rest }: { tone?: Tone } & ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-md px-2 text-xs font-medium leading-none whitespace-nowrap",
        tones[tone],
        className,
      )}
      {...rest}
    />
  );
}

export const Badge = Tag;
