import { redirect } from "next/navigation";

// SCRUM-142: el asistente vive ahora en la portada. Se mantiene /chat para los enlaces antiguos.
export default async function ChatPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = (await searchParams).q?.trim();
  redirect(q ? `/?${new URLSearchParams({ q })}` : "/");
}
