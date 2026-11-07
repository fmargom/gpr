/** Estados reutilizables: carga, error y vacío. Ninguna pantalla se queda en blanco. */
import Link from "next/link";

export function Spinner({ label = "Cargando…" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 text-muted">
      <span aria-hidden className="size-5 animate-spin rounded-full border-2 border-line border-t-brand" />
      <span>{label}</span>
    </div>
  );
}

export function ResultSkeleton({ count = 3 }: { count?: number }) {
  return (
    <ul aria-hidden className="space-y-3">
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className="animate-pulse rounded-xl border border-line p-5">
          <div className="h-5 w-2/3 rounded bg-line" />
          <div className="mt-3 h-4 w-1/3 rounded bg-line" />
          <div className="mt-4 flex gap-2">
            <div className="h-6 w-28 rounded-full bg-line" />
            <div className="h-6 w-36 rounded-full bg-line" />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function ErrorState({
  title = "Algo ha fallado",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-5 text-red-900">
      <p className="font-medium">{title}</p>
      <p className="mt-1 text-sm">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md border border-red-300 bg-white px-3 py-1.5 text-sm font-medium hover:bg-red-100"
        >
          Reintentar
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line bg-surface p-8 text-center">
      <p className="font-medium text-ink">{title}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
      <Link href="/" className="mt-4 inline-block text-sm font-medium text-brand hover:underline">
        Volver al inicio
      </Link>
    </div>
  );
}
