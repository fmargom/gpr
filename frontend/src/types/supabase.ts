// Tipos de la base de datos (SCRUM-58), con el mismo formato que `supabase gen types typescript`.
//
// Escrito a mano a partir de db/create_schema.sql y db/rls.sql porque el proyecto Supabase aún no
// tiene el esquema cargado (SCRUM-71). Solo incluye las columnas que el rol `anon` puede leer
// (embedding y search_tsv están ocultas). Cuando el esquema esté en Supabase, regenerar con:
//
//   npx supabase gen types typescript --project-id <ref> --schema public > src/types/supabase.ts
//
// y revisar que el build sigue pasando.

export type Json = string | number | boolean | null | { [key: string]: Json | undefined } | Json[];

export type Database = {
  public: {
    Tables: {
      university: {
        Row: {
          id: number;
          code: string;
          name: string;
          short_name: string | null;
          city: string;
          region: string | null;
          ror_id: string | null;
          website: string | null;
          source_url: string;
          retrieved_at: string;
          created_at: string;
          updated_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [];
      };
      research_group: {
        Row: {
          id: number;
          university_id: number;
          external_id: string;
          name: string;
          acronym: string | null;
          group_type: string;
          description: string | null;
          area: string | null;
          parent_unit: string | null;
          website: string | null;
          language: string | null;
          official_url: string;
          source_url: string;
          retrieved_at: string;
          created_at: string;
          updated_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [
          {
            foreignKeyName: "research_group_university_id_fkey";
            columns: ["university_id"];
            isOneToOne: false;
            referencedRelation: "university";
            referencedColumns: ["id"];
          },
        ];
      };
      research_line: {
        Row: {
          id: number;
          group_id: number;
          external_id: string | null;
          name: string;
          description: string | null;
          category: string | null;
          language: string | null;
          source_url: string;
          retrieved_at: string;
          created_at: string;
          updated_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [
          {
            foreignKeyName: "research_line_group_id_fkey";
            columns: ["group_id"];
            isOneToOne: false;
            referencedRelation: "research_group";
            referencedColumns: ["id"];
          },
        ];
      };
      researcher: {
        Row: {
          id: number;
          university_id: number;
          external_id: string | null;
          full_name: string;
          normalized_name: string;
          orcid: string | null;
          position: string | null;
          profile_url: string | null;
          source_url: string;
          retrieved_at: string;
          created_at: string;
          updated_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [
          {
            foreignKeyName: "researcher_university_id_fkey";
            columns: ["university_id"];
            isOneToOne: false;
            referencedRelation: "university";
            referencedColumns: ["id"];
          },
        ];
      };
      group_researcher: {
        Row: {
          group_id: number;
          researcher_id: number;
          role: string;
          source_url: string;
          retrieved_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [
          {
            foreignKeyName: "group_researcher_group_id_fkey";
            columns: ["group_id"];
            isOneToOne: false;
            referencedRelation: "research_group";
            referencedColumns: ["id"];
          },
          {
            foreignKeyName: "group_researcher_researcher_id_fkey";
            columns: ["researcher_id"];
            isOneToOne: false;
            referencedRelation: "researcher";
            referencedColumns: ["id"];
          },
        ];
      };
    };
    Views: { [_ in never]: never };
    Functions: { [_ in never]: never };
    Enums: { [_ in never]: never };
    CompositeTypes: { [_ in never]: never };
  };
};

export type Tables<T extends keyof Database["public"]["Tables"]> = Database["public"]["Tables"][T]["Row"];
