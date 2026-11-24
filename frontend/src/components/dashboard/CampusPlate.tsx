import Image from "next/image";
import { cn } from "@/components/ui";
import type { CreditedImage } from "@/lib/images";

/**
 * Foto de campus tratada como grabado en duotono tinta/papel (DESIGN.md §9): escala de grises fundida
 * con el papel (multiply de día, luminosity en modo lámpara). Nunca a sangre ni con overlays de color.
 * El crédito (autor, licencia y fuente) va siempre visible en un folio debajo.
 */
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
      <div className={cn("relative overflow-hidden border border-rule bg-paper-deep", ratio)}>
        {image ? (
          <Image
            src={image.src}
            alt={image.alt}
            fill
            sizes={sizes}
            priority={priority}
            className="object-cover contrast-[1.15] grayscale mix-blend-multiply dark:opacity-75 dark:mix-blend-luminosity"
          />
        ) : (
          <div aria-hidden className="grid size-full place-items-center">
            <span className="folio">Sin lámina fotográfica</span>
          </div>
        )}
      </div>
      {(image || fallbackCredit) && (
        <figcaption className="folio relative z-10 mt-2 leading-relaxed">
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
