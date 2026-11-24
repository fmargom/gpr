import Image from "next/image";
import { cn } from "@/components/ui";
import type { CreditedImage } from "@/lib/images";

/** Foto de campus a color con su crédito (autor, licencia y fuente) siempre visible debajo (SCRUM-141). */
export function CampusPlate({
  image,
  fallbackCredit,
  priority,
  sizes = "(min-width: 1024px) 40vw, 100vw",
  className,
  ratio = "aspect-[4/3]",
}: {
  image?: CreditedImage;
  fallbackCredit?: string | null;
  priority?: boolean;
  sizes?: string;
  className?: string;
  ratio?: string;
}) {
  return (
    <figure className={cn("m-0", className)}>
      <div className={cn("relative overflow-hidden rounded-[var(--radius-plate)] bg-paper-deep", ratio)}>
        {image ? (
          <Image
            src={image.src}
            alt={image.alt}
            fill
            sizes={sizes}
            priority={priority}
            className="object-cover"
          />
        ) : (
          <div aria-hidden className="grid size-full place-items-center">
            <span className="text-sm text-ink-subtle">Sin foto</span>
          </div>
        )}
      </div>
      {(image || fallbackCredit) && (
        <figcaption className="relative z-10 mt-2 text-xs leading-relaxed text-ink-subtle">
          {image ? (
            <>
              Foto: {image.credit.author} ·{" "}
              {image.credit.licenseUrl ? (
                <a href={image.credit.licenseUrl} className="underline decoration-rule underline-offset-2 hover:text-ink" rel="license noopener" target="_blank">
                  {image.credit.license}
                </a>
              ) : (
                image.credit.license
              )}{" "}
              ·{" "}
              <a href={image.credit.sourcePage} className="underline decoration-rule underline-offset-2 hover:text-ink" rel="noopener" target="_blank">
                Wikimedia Commons
              </a>
            </>
          ) : (
            <>Foto: {fallbackCredit}</>
          )}
        </figcaption>
      )}
    </figure>
  );
}
