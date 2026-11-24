import type { Metadata } from "next";
import { Report } from "@/components/report/Report";

export const metadata: Metadata = { title: "Informe" };

// SCRUM-86 / SCRUM-118: informe narrativo («cuaderno de expedición»). Se llega desde «Ver sugerencia completa».
export default function ReportPage() {
  return <Report />;
}
