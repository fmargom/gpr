// Valores permitidos por los CHECK de db/create_schema.sql. supabase gen types los genera como `string`,
// así que se definen aquí (y no en supabase.ts, que se regenera).
export type GroupType = "group" | "institute" | "department" | "centre" | "other";
export type MemberRole = "director" | "member" | "collaborator" | "unknown";
