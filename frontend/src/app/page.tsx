import { Suspense } from "react";
import { ChatRoute } from "@/components/ChatRoute";
import { getCoverage } from "@/lib/landing";

// SCRUM-142: la portada es el asistente. La conversación se gestiona en el cliente (?c=, ?q=, ?n=), así la
// página no depende de la URL y no se vuelve a pedir al servidor mientras se conversa. Cifras cacheadas 1 h.
export const revalidate = 3600;

export default async function HomePage() {
  const coverage = await getCoverage();
  return (
    <Suspense>
      <ChatRoute coverage={coverage} />
    </Suspense>
  );
}
