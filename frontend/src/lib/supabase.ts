/**
 * Cliente de Supabase para las lecturas de datos (SCRUM-58). Usa SOLO la clave publicable (anon),
 * que tiene permisos de lectura limitados por RLS. La clave service_role nunca se usa en el frontend.
 */
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import type { Database } from "@/types/supabase";

let client: SupabaseClient<Database> | null = null;

export class SupabaseConfigError extends Error {}

export function getSupabase(): SupabaseClient<Database> {
  if (client) return client;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) {
    throw new SupabaseConfigError("Falta configurar NEXT_PUBLIC_SUPABASE_URL o NEXT_PUBLIC_SUPABASE_ANON_KEY");
  }
  client = createClient<Database>(url, key, { auth: { persistSession: false } });
  return client;
}
