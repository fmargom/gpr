import { EmptyState } from "@/components/States";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <EmptyState title="Página no encontrada" />
    </div>
  );
}
