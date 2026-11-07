-- Elimina solo los datos sintéticos de seed.sql (external_id 'SEED-%').
-- Las universidades se conservan: son reales y las reutiliza la carga del dataset.
SET search_path = public, extensions;
BEGIN;
DELETE FROM research_group WHERE external_id LIKE 'SEED-%';   -- cascada a líneas y pertenencias
DELETE FROM researcher     WHERE external_id LIKE 'SEED-%';
COMMIT;
