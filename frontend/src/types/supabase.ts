// Generado desde la base de datos de Supabase (proyecto ckojixuixisyacxvugzc) — NO editar a mano.
// (Excepción SCRUM-98: tablas y columnas nuevas añadidas a mano a partir de db/create_schema.sql;
//  regenerar cuando la migración esté aplicada.)
// Regenerar tras cambiar db/*.sql:
//   npx supabase gen types typescript --project-id ckojixuixisyacxvugzc --schema public > src/types/supabase.ts
// Ojo: incluye `embedding` y `search_tsv`, pero el rol anon NO puede leerlas (db/rls.sql):
// en supabase-js listar siempre las columnas, nunca select('*').

export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "14.18"
  }
  public: {
    Tables: {
      group_project: {
        Row: {
          group_id: number
          project_id: number
          retrieved_at: string
          role: string
          source_url: string
        }
        Insert: {
          group_id: number
          project_id: number
          retrieved_at?: string
          role?: string
          source_url: string
        }
        Update: {
          group_id?: number
          project_id?: number
          retrieved_at?: string
          role?: string
          source_url?: string
        }
        Relationships: [
          {
            foreignKeyName: "group_project_group_id_fkey"
            columns: ["group_id"]
            isOneToOne: false
            referencedRelation: "research_group"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "group_project_project_id_fkey"
            columns: ["project_id"]
            isOneToOne: false
            referencedRelation: "project"
            referencedColumns: ["id"]
          },
        ]
      }
      group_publication: {
        Row: {
          group_id: number
          publication_id: number
          retrieved_at: string
          source_url: string
        }
        Insert: {
          group_id: number
          publication_id: number
          retrieved_at?: string
          source_url: string
        }
        Update: {
          group_id?: number
          publication_id?: number
          retrieved_at?: string
          source_url?: string
        }
        Relationships: [
          {
            foreignKeyName: "group_publication_group_id_fkey"
            columns: ["group_id"]
            isOneToOne: false
            referencedRelation: "research_group"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "group_publication_publication_id_fkey"
            columns: ["publication_id"]
            isOneToOne: false
            referencedRelation: "publication"
            referencedColumns: ["id"]
          },
        ]
      }
      group_researcher: {
        Row: {
          group_id: number
          researcher_id: number
          retrieved_at: string
          role: string
          source_url: string
        }
        Insert: {
          group_id: number
          researcher_id: number
          retrieved_at?: string
          role?: string
          source_url: string
        }
        Update: {
          group_id?: number
          researcher_id?: number
          retrieved_at?: string
          role?: string
          source_url?: string
        }
        Relationships: [
          {
            foreignKeyName: "group_researcher_group_id_fkey"
            columns: ["group_id"]
            isOneToOne: false
            referencedRelation: "research_group"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "group_researcher_researcher_id_fkey"
            columns: ["researcher_id"]
            isOneToOne: false
            referencedRelation: "researcher"
            referencedColumns: ["id"]
          },
        ]
      }
      opportunity: {
        Row: {
          created_at: string
          deadline: string | null
          description: string | null
          eligibility: string | null
          embedding: string | null
          id: number
          level: string | null
          location: string | null
          organization: string | null
          retrieved_at: string
          source: string
          source_url: string
          status: string
          title: string
          type: string
          updated_at: string
          url: string
        }
        Insert: {
          created_at?: string
          deadline?: string | null
          description?: string | null
          eligibility?: string | null
          embedding?: string | null
          id?: never
          level?: string | null
          location?: string | null
          organization?: string | null
          retrieved_at?: string
          source: string
          source_url: string
          status?: string
          title: string
          type?: string
          updated_at?: string
          url: string
        }
        Update: {
          created_at?: string
          deadline?: string | null
          description?: string | null
          eligibility?: string | null
          embedding?: string | null
          id?: never
          level?: string | null
          location?: string | null
          organization?: string | null
          retrieved_at?: string
          source?: string
          source_url?: string
          status?: string
          title?: string
          type?: string
          updated_at?: string
          url?: string
        }
        Relationships: []
      }
      opportunity_group: {
        Row: {
          group_id: number
          opportunity_id: number
          score: number | null
        }
        Insert: {
          group_id: number
          opportunity_id: number
          score?: number | null
        }
        Update: {
          group_id?: number
          opportunity_id?: number
          score?: number | null
        }
        Relationships: [
          {
            foreignKeyName: "opportunity_group_group_id_fkey"
            columns: ["group_id"]
            isOneToOne: false
            referencedRelation: "research_group"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "opportunity_group_opportunity_id_fkey"
            columns: ["opportunity_id"]
            isOneToOne: false
            referencedRelation: "opportunity"
            referencedColumns: ["id"]
          },
        ]
      }
      project: {
        Row: {
          acronym: string | null
          budget_eur: number | null
          created_at: string
          description: string | null
          embedding: string | null
          end_date: string | null
          external_id: string
          id: number
          programme: string | null
          retrieved_at: string
          source: string
          source_url: string
          start_date: string | null
          title: string
          updated_at: string
          url: string | null
        }
        Insert: {
          acronym?: string | null
          budget_eur?: number | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          end_date?: string | null
          external_id: string
          id?: never
          programme?: string | null
          retrieved_at?: string
          source: string
          source_url: string
          start_date?: string | null
          title: string
          updated_at?: string
          url?: string | null
        }
        Update: {
          acronym?: string | null
          budget_eur?: number | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          end_date?: string | null
          external_id?: string
          id?: never
          programme?: string | null
          retrieved_at?: string
          source?: string
          source_url?: string
          start_date?: string | null
          title?: string
          updated_at?: string
          url?: string | null
        }
        Relationships: []
      }
      publication: {
        Row: {
          abstract: string | null
          cited_by_count: number
          created_at: string
          doi: string | null
          id: number
          openalex_id: string | null
          pub_type: string | null
          retrieved_at: string
          source_url: string
          title: string
          updated_at: string
          url: string | null
          venue: string | null
          year: number | null
        }
        Insert: {
          abstract?: string | null
          cited_by_count?: number
          created_at?: string
          doi?: string | null
          id?: never
          openalex_id?: string | null
          pub_type?: string | null
          retrieved_at?: string
          source_url: string
          title: string
          updated_at?: string
          url?: string | null
          venue?: string | null
          year?: number | null
        }
        Update: {
          abstract?: string | null
          cited_by_count?: number
          created_at?: string
          doi?: string | null
          id?: never
          openalex_id?: string | null
          pub_type?: string | null
          retrieved_at?: string
          source_url?: string
          title?: string
          updated_at?: string
          url?: string | null
          venue?: string | null
          year?: number | null
        }
        Relationships: []
      }
      research_group: {
        Row: {
          acronym: string | null
          active: boolean
          area: string | null
          created_at: string
          description: string | null
          embedding: string | null
          external_id: string
          group_type: string
          id: number
          language: string | null
          last_seen_at: string | null
          name: string
          official_url: string
          parent_unit: string | null
          retrieved_at: string
          search_tsv: unknown
          source_url: string
          university_id: number
          updated_at: string
          website: string | null
        }
        Insert: {
          acronym?: string | null
          active?: boolean
          area?: string | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          external_id: string
          group_type?: string
          id?: never
          language?: string | null
          last_seen_at?: string | null
          name: string
          official_url: string
          parent_unit?: string | null
          retrieved_at?: string
          search_tsv?: unknown
          source_url: string
          university_id: number
          updated_at?: string
          website?: string | null
        }
        Update: {
          acronym?: string | null
          active?: boolean
          area?: string | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          external_id?: string
          group_type?: string
          id?: never
          language?: string | null
          last_seen_at?: string | null
          name?: string
          official_url?: string
          parent_unit?: string | null
          retrieved_at?: string
          search_tsv?: unknown
          source_url?: string
          university_id?: number
          updated_at?: string
          website?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "research_group_university_id_fkey"
            columns: ["university_id"]
            isOneToOne: false
            referencedRelation: "university"
            referencedColumns: ["id"]
          },
        ]
      }
      research_line: {
        Row: {
          category: string | null
          created_at: string
          description: string | null
          embedding: string | null
          external_id: string | null
          group_id: number
          id: number
          language: string | null
          name: string
          retrieved_at: string
          search_tsv: unknown
          source_url: string
          updated_at: string
        }
        Insert: {
          category?: string | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          external_id?: string | null
          group_id: number
          id?: never
          language?: string | null
          name: string
          retrieved_at?: string
          search_tsv?: unknown
          source_url: string
          updated_at?: string
        }
        Update: {
          category?: string | null
          created_at?: string
          description?: string | null
          embedding?: string | null
          external_id?: string | null
          group_id?: number
          id?: never
          language?: string | null
          name?: string
          retrieved_at?: string
          search_tsv?: unknown
          source_url?: string
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "research_line_group_id_fkey"
            columns: ["group_id"]
            isOneToOne: false
            referencedRelation: "research_group"
            referencedColumns: ["id"]
          },
        ]
      }
      researcher: {
        Row: {
          created_at: string
          external_id: string | null
          full_name: string
          id: number
          normalized_name: string
          orcid: string | null
          position: string | null
          profile_url: string | null
          retrieved_at: string
          source_url: string
          university_id: number
          updated_at: string
        }
        Insert: {
          created_at?: string
          external_id?: string | null
          full_name: string
          id?: never
          normalized_name: string
          orcid?: string | null
          position?: string | null
          profile_url?: string | null
          retrieved_at?: string
          source_url: string
          university_id: number
          updated_at?: string
        }
        Update: {
          created_at?: string
          external_id?: string | null
          full_name?: string
          id?: never
          normalized_name?: string
          orcid?: string | null
          position?: string | null
          profile_url?: string | null
          retrieved_at?: string
          source_url?: string
          university_id?: number
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "researcher_university_id_fkey"
            columns: ["university_id"]
            isOneToOne: false
            referencedRelation: "university"
            referencedColumns: ["id"]
          },
        ]
      }
      researcher_publication: {
        Row: {
          author_position: number | null
          publication_id: number
          researcher_id: number
          retrieved_at: string
          source_url: string
        }
        Insert: {
          author_position?: number | null
          publication_id: number
          researcher_id: number
          retrieved_at?: string
          source_url: string
        }
        Update: {
          author_position?: number | null
          publication_id?: number
          researcher_id?: number
          retrieved_at?: string
          source_url?: string
        }
        Relationships: [
          {
            foreignKeyName: "researcher_publication_publication_id_fkey"
            columns: ["publication_id"]
            isOneToOne: false
            referencedRelation: "publication"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "researcher_publication_researcher_id_fkey"
            columns: ["researcher_id"]
            isOneToOne: false
            referencedRelation: "researcher"
            referencedColumns: ["id"]
          },
        ]
      }
      source_record: {
        Row: {
          entity_id: number
          entity_type: string
          id: number
          raw_hash: string | null
          retrieved_at: string
          source_name: string
          source_url: string
        }
        Insert: {
          entity_id: number
          entity_type: string
          id?: never
          raw_hash?: string | null
          retrieved_at?: string
          source_name: string
          source_url: string
        }
        Update: {
          entity_id?: number
          entity_type?: string
          id?: never
          raw_hash?: string | null
          retrieved_at?: string
          source_name?: string
          source_url?: string
        }
        Relationships: []
      }
      university: {
        Row: {
          city: string
          code: string
          created_at: string
          id: number
          image_credit: string | null
          image_url: string | null
          latitude: number | null
          logo_url: string | null
          longitude: number | null
          name: string
          region: string | null
          retrieved_at: string
          ror_id: string | null
          short_name: string | null
          source_url: string
          updated_at: string
          website: string | null
        }
        Insert: {
          city: string
          code: string
          created_at?: string
          id?: never
          image_credit?: string | null
          image_url?: string | null
          latitude?: number | null
          logo_url?: string | null
          longitude?: number | null
          name: string
          region?: string | null
          retrieved_at?: string
          ror_id?: string | null
          short_name?: string | null
          source_url: string
          updated_at?: string
          website?: string | null
        }
        Update: {
          city?: string
          code?: string
          created_at?: string
          id?: never
          image_credit?: string | null
          image_url?: string | null
          latitude?: number | null
          logo_url?: string | null
          longitude?: number | null
          name?: string
          region?: string | null
          retrieved_at?: string
          ror_id?: string | null
          short_name?: string | null
          source_url?: string
          updated_at?: string
          website?: string | null
        }
        Relationships: []
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      f_unaccent: { Args: { "": string }; Returns: string }
      gpr_filtered_groups: {
        Args: { p_cities: string[]; p_universities: string[] }
        Returns: {
          group_id: number
        }[]
      }
      gpr_stopwords: { Args: never; Returns: string[] }
      gpr_tsquery: { Args: { q: string }; Returns: unknown }
      search_lexical: {
        Args: {
          p_cities?: string[]
          p_group_types?: string[]
          p_limit?: number
          p_offset?: number
          p_universities?: string[]
          q: string
        }
        Returns: {
          acronym: string
          city: string
          group_id: number
          group_name: string
          group_type: string
          matched_fields: string[]
          matched_lines: Json
          official_url: string
          score: number
          total_count: number
          university_code: string
          university_name: string
        }[]
      }
      search_semantic: {
        Args: {
          p_cities?: string[]
          p_limit?: number
          p_universities?: string[]
          query_embedding: string
        }
        Returns: {
          group_id: number
          line_id: number
          line_name: string
          score: number
        }[]
      }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends (DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never) = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends (PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never) = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {},
  },
} as const
