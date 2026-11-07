import { EmptyState } from "@/components/States";

export default function GroupNotFound() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <EmptyState title="No encontramos este grupo">
        Puede que el enlace sea incorrecto o que el grupo ya no exista.
      </EmptyState>
    </div>
  );
}
