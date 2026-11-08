"use client";

import { useEffect } from "react";
import { warmUpApi } from "@/lib/api";

/** Despierta el backend al cargar cualquier página (arranque en frío de Render). No pinta nada. */
export function WarmUp() {
  useEffect(() => warmUpApi(), []);
  return null;
}
