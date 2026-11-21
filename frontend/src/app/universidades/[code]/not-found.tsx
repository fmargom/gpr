import { ButtonLink } from "@/components/ui";

export default function UniversityNotFound() {
  return (
    <div className="mx-auto max-w-[88rem] px-4 py-24 sm:px-8">
      <p className="folio">Error 404 · Sin catalogar</p>
      <h1 className="mt-4 max-w-[18ch] font-display text-display-sm font-light">
        No tenemos un herbario de esa <em>universidad</em>
      </h1>
      <p className="mt-6 max-w-[60ch] text-lg text-ink-muted">Puede que el código no exista o que aún no esté en la colección.</p>
      <ButtonLink href="/universidades" arrow className="mt-8">
        Ver todas las universidades
      </ButtonLink>
    </div>
  );
}
