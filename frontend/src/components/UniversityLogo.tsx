import { cn } from "@/components/ui";
import { universityImage } from "@/lib/images";

const SIZES = { sm: "size-8 rounded-md p-1", md: "size-10 rounded-lg p-1.5", lg: "size-14 rounded-xl p-2" } as const;

/**
 * Logotipo de la universidad sobre una placa blanca (SCRUM-141). Si no hay un logo con licencia libre
 * (UNIRIOJA, UBU) se muestra su sigla, para que todas las fichas se reconozcan igual.
 */
export function UniversityLogo({
  code,
  name,
  size = "md",
  className,
}: {
  code: string;
  name?: string;
  size?: keyof typeof SIZES;
  className?: string;
}) {
  const logo = universityImage(code).logo;
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center overflow-hidden border border-rule bg-white",
        SIZES[size],
        className,
      )}
      title={name ?? code}
    >
      {logo ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={logo.src} alt={logo.alt} className="size-full object-contain" loading="lazy" />
      ) : (
        <span aria-label={name ?? code} className="text-[0.625rem] font-semibold tracking-tight text-neutral-700">
          {code.length > 4 ? code.slice(0, 3) : code}
        </span>
      )}
    </span>
  );
}
