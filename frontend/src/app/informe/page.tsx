import type { Metadata } from "next";
import { Report } from "@/components/report/Report";

export const metadata: Metadata = { title: "Informe" };

// SCRUM-86: informe narrativo con gráficas. Se llega desde el botón «Ver sugerencia completa» del asistente.
export default function ReportPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <Report />
    </div>
  );
}
