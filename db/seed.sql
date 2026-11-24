-- =============================================================================
-- seed.sql — Datos SINTÉTICOS mínimos (SCRUM-29)
--
-- 3 universidades, 10 grupos, 30 líneas, 4 capacidades, 15 investigadores (4 de ellos en
-- varios grupos, para probar la relación N:M).
--
-- Los grupos, líneas e investigadores son FICTICIOS: external_id empieza por
-- 'SEED-' y las URLs apuntan a example.org. Las universidades sí son reales,
-- pero sin ror_id (se asigna en SCRUM-37).
--
-- Idempotente (ON CONFLICT DO NOTHING). Uso:
--   make db-seed      o      psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/seed.sql
-- Para borrar solo los datos sintéticos: make db-unseed
-- =============================================================================

SET search_path = public, extensions;

BEGIN;

-- -----------------------------------------------------------------------------
-- Universidades
-- -----------------------------------------------------------------------------
INSERT INTO university (code, name, short_name, city, region, website, source_url) VALUES
  ('UPV', 'Universitat Politècnica de València', 'UPV', 'Valencia', 'Comunitat Valenciana',
          'https://www.upv.es', 'https://aplicat.upv.es/exploraupv/'),
  ('UV',  'Universitat de València',             'UV',  'Valencia', 'Comunitat Valenciana',
          'https://www.uv.es',  'https://www.uv.es/oferta-cientific-tecnologica/'),
  ('UC3M','Universidad Carlos III de Madrid',     'UC3M','Madrid',   'Comunidad de Madrid',
          'https://www.uc3m.es', 'https://researchportal.uc3m.es/')
ON CONFLICT (code) DO NOTHING;

-- Coordenadas (SCRUM-89): solo si faltan, para no pisar las del dataset real
UPDATE university u SET latitude = c.lat, longitude = c.lon
FROM (VALUES ('UPV', 39.4816, -0.3436), ('UV', 39.4783, -0.3619), ('UC3M', 40.3166, -3.7266)) AS c(code, lat, lon)
WHERE u.code = c.code AND u.latitude IS NULL;

-- -----------------------------------------------------------------------------
-- Grupos (10)
-- -----------------------------------------------------------------------------
INSERT INTO research_group
  (university_id, external_id, name, acronym, group_type, description, area, parent_unit, language, official_url, source_url)
SELECT u.id, g.external_id, g.name, g.acronym, g.group_type, g.description, g.area, g.parent_unit, g.language,
       'https://example.org/seed/' || lower(g.code) || '/' || g.external_id,
       'https://example.org/seed/' || lower(g.code) || '/' || g.external_id
FROM (VALUES
  ('UPV','SEED-UPV-01','Instituto de Sistemas Inteligentes Aplicados','ISIA','institute',
   'Instituto dedicado al aprendizaje automático, la visión por computador y el procesamiento del lenguaje natural aplicados a la industria.',
   'Inteligencia artificial y robótica', NULL, 'es'),
  ('UPV','SEED-UPV-02','Instituto de Ingeniería Hídrica y Ambiental','IIHA','institute',
   'Investigación en gestión de recursos hídricos, calidad de aguas y adaptación al cambio climático.',
   'Clima, energía y medio ambiente', NULL, 'es'),
  ('UPV','SEED-UPV-03','Departamento de Ingeniería de Materiales Avanzados',NULL,'department',
   'Desarrollo y caracterización de materiales compuestos, cerámicos y polímeros para aplicaciones de alto rendimiento.',
   'Materiales avanzados', NULL, 'es'),
  ('UPV','SEED-UPV-04','Centro de Investigación en Movilidad Sostenible','CIMS','centre',
   'Motores eficientes, electrificación del transporte y planificación de la movilidad urbana.',
   'Clima, energía y movilidad', NULL, 'es'),
  ('UV','SEED-UV-01','Grup d''Investigació en Bioinformàtica i Genòmica','BIOGEN','group',
   'Anàlisi de dades genòmiques, evolució molecular i desenvolupament d''eines bioinformàtiques.',
   'Salut', 'Departament de Genètica', 'ca'),
  ('UV','SEED-UV-02','Grupo de Investigación en Economía Digital','ECODIG','group',
   'Estudio del impacto económico de la digitalización, plataformas digitales y comercio electrónico.',
   'Cultura, creatividad y sociedad inclusiva', 'Departamento de Economía Aplicada', 'es'),
  ('UV','SEED-UV-03','Research Group on Quantum Materials','QMAT','group',
   'Synthesis and characterisation of molecular magnets and quantum materials for spintronics and quantum computing.',
   'Mundo digital, industria y espacio', 'Instituto de Ciencia Molecular', 'en'),
  ('UC3M','SEED-UC3M-01','Grupo de Neurociencia Cognitiva y Conducta','NEUROCOG','group',
   'Bases neurales de la atención, la memoria y la toma de decisiones mediante técnicas de neuroimagen.',
   'Ciencias de la salud', 'Departamento de Psicología Experimental', 'es'),
  ('UC3M','SEED-UC3M-02','Grupo de Sistemas Inteligentes y Ciencia de Datos','SICD','group',
   'Minería de datos, aprendizaje automático explicable y sistemas de recomendación.',
   'Tecnologías de la información y la comunicación', 'Departamento de Ciencias de la Computación e IA', 'es'),
  ('UC3M','SEED-UC3M-03','Grupo de Patrimonio Histórico y Territorio','PATRIM','group',
   NULL,  -- caso real frecuente: grupo sin descripción (ver política de nulos)
   'Humanidades', 'Departamento de Historia del Arte', 'es')
) AS g(code, external_id, name, acronym, group_type, description, area, parent_unit, language)
JOIN university u ON u.code = g.code
ON CONFLICT (university_id, external_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Líneas (30, 3 por grupo)
-- -----------------------------------------------------------------------------
INSERT INTO research_line (group_id, name, description, category, language, source_url)
SELECT rg.id, l.name, l.description, l.category, rg.language, rg.source_url
FROM (VALUES
  ('SEED-UPV-01','Visión por computador industrial','Inspección visual automática y detección de defectos en líneas de producción.','Inteligencia artificial'),
  ('SEED-UPV-01','Procesamiento del lenguaje natural','Traducción automática, reconocimiento de voz y análisis de texto.','Inteligencia artificial'),
  ('SEED-UPV-01','Aprendizaje automático explicable','Modelos interpretables para la toma de decisiones en entornos regulados.','Inteligencia artificial'),
  ('SEED-UPV-02','Calidad de aguas continentales','Monitorización de nutrientes y contaminantes en lagos y embalses.','Calidad de aguas'),
  ('SEED-UPV-02','Modelación hidrológica','Modelos de cuencas para la gestión de sequías e inundaciones.','Hidrología'),
  ('SEED-UPV-02','Tratamiento de aguas residuales','Depuración mediante humedales artificiales y reactores biológicos.','Calidad de aguas'),
  ('SEED-UPV-03','Materiales compuestos de matriz polimérica','Diseño de composites reforzados con fibras naturales.','Materiales'),
  ('SEED-UPV-03','Cerámicas técnicas','Sinterización y propiedades mecánicas de cerámicas avanzadas.','Materiales'),
  ('SEED-UPV-03','Fabricación aditiva de metales',NULL,'Fabricación'),
  ('SEED-UPV-04','Electrificación del transporte','Baterías, sistemas de carga e integración en la red eléctrica.','Movilidad'),
  ('SEED-UPV-04','Motores de combustión de bajas emisiones','Combustibles sintéticos e hidrógeno en motores alternativos.','Movilidad'),
  ('SEED-UPV-04','Planificación de la movilidad urbana','Modelos de demanda y diseño de redes de transporte público.','Territorio'),
  ('SEED-UV-01','Genòmica evolutiva','Evolució de genomes bacterians i virals.',NULL),
  ('SEED-UV-01','Eines bioinformàtiques','Desenvolupament de programari per a l''anàlisi de seqüències.',NULL),
  ('SEED-UV-01','Medicina de precisió','Integració de dades genòmiques i clíniques.',NULL),
  ('SEED-UV-02','Economía de plataformas','Competencia y regulación de plataformas digitales.',NULL),
  ('SEED-UV-02','Comercio electrónico y pymes','Adopción del comercio electrónico en pequeñas empresas.',NULL),
  ('SEED-UV-02','Digitalización del sector público',NULL,NULL),
  ('SEED-UV-03','Molecular magnetism','Design of single-molecule magnets.',NULL),
  ('SEED-UV-03','Spintronics','Molecular spintronic devices.',NULL),
  ('SEED-UV-03','Molecular qubits','Molecular spin qubits for quantum computing.',NULL),
  ('SEED-UC3M-01','Atención y control cognitivo','Mecanismos atencionales estudiados con EEG y fMRI.',NULL),
  ('SEED-UC3M-01','Memoria de trabajo','Capacidad y entrenamiento de la memoria de trabajo.',NULL),
  ('SEED-UC3M-01','Toma de decisiones','Neuroeconomía y sesgos en la toma de decisiones.',NULL),
  ('SEED-UC3M-02','Sistemas de recomendación','Recomendadores híbridos y evaluación offline.',NULL),
  ('SEED-UC3M-02','Aprendizaje automático explicable','Explicabilidad en modelos de caja negra.',NULL),
  ('SEED-UC3M-02','Minería de datos en salud','Predicción de riesgo clínico a partir de historias electrónicas.',NULL),
  ('SEED-UC3M-03','Arquitectura histórica','Estudio y conservación del patrimonio arquitectónico.',NULL),
  ('SEED-UC3M-03','Paisaje cultural',NULL,NULL),
  ('SEED-UC3M-03','Patrimonio digital','Digitalización 3D y difusión del patrimonio.',NULL)
) AS l(group_ext, name, description, category)
JOIN research_group rg ON rg.external_id = l.group_ext
ON CONFLICT (group_id, name) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Investigadores (15, ficticios)
-- -----------------------------------------------------------------------------
INSERT INTO researcher (university_id, external_id, full_name, normalized_name, position, source_url)
SELECT u.id, r.external_id, r.full_name,
       lower(f_unaccent(r.full_name)), r.position,
       'https://example.org/seed/' || lower(r.code) || '/' || r.external_id
FROM (VALUES
  ('UPV','SEED-R-01','García López, Ana','Catedrática de Universidad'),
  ('UPV','SEED-R-02','Martínez Ruiz, Pablo','Profesor Titular'),
  ('UPV','SEED-R-03','Sánchez Vidal, Lucía','Investigadora postdoctoral'),
  ('UPV','SEED-R-04','Fernández Soler, Jordi','Profesor Titular'),
  ('UPV','SEED-R-05','Navarro Gil, Elena',NULL),
  ('UV','SEED-R-06','Ferrer i Puig, Marta','Catedràtica d''Universitat'),
  ('UV','SEED-R-07','Romero Blasco, Iván','Profesor Contratado Doctor'),
  ('UV','SEED-R-08','Smith, John','Distinguished Researcher'),
  ('UV','SEED-R-09','Climent Mora, Teresa',NULL),
  ('UV','SEED-R-10','Vidal Castells, Pau','Investigador predoctoral'),
  ('UC3M','SEED-R-11','Jiménez Ortega, Carmen','Catedrática de Universidad'),
  ('UC3M','SEED-R-12','Moreno Delgado, Rafael','Profesor Titular'),
  ('UC3M','SEED-R-13','Ruiz Pérez, Alba','Profesora Ayudante Doctora'),
  ('UC3M','SEED-R-14','Torres Molina, Javier',NULL),
  ('UC3M','SEED-R-15','López Castillo, Irene','Investigadora Ramón y Cajal')
) AS r(code, external_id, full_name, position)
JOIN university u ON u.code = r.code
ON CONFLICT DO NOTHING;

-- -----------------------------------------------------------------------------
-- Pertenencia a grupos (N:M con rol). R-02, R-05, R-08 y R-12 están en 2 grupos.
-- -----------------------------------------------------------------------------
INSERT INTO group_researcher (group_id, researcher_id, role, source_url)
SELECT rg.id, r.id, m.role, rg.source_url
FROM (VALUES
  ('SEED-UPV-01','SEED-R-01','director'),
  ('SEED-UPV-01','SEED-R-02','member'),
  ('SEED-UPV-01','SEED-R-03','member'),
  ('SEED-UPV-02','SEED-R-04','director'),
  ('SEED-UPV-03','SEED-R-02','director'),      -- multigrupo
  ('SEED-UPV-03','SEED-R-05','member'),
  ('SEED-UPV-04','SEED-R-05','unknown'),       -- multigrupo; fuente sin rol explícito
  ('SEED-UV-01','SEED-R-06','director'),
  ('SEED-UV-01','SEED-R-10','member'),
  ('SEED-UV-02','SEED-R-07','director'),
  ('SEED-UV-02','SEED-R-08','collaborator'),   -- multigrupo
  ('SEED-UV-03','SEED-R-08','director'),
  ('SEED-UV-03','SEED-R-09','member'),
  ('SEED-UC3M-01','SEED-R-11','director'),
  ('SEED-UC3M-01','SEED-R-12','member'),
  ('SEED-UC3M-02','SEED-R-12','director'),      -- multigrupo
  ('SEED-UC3M-02','SEED-R-13','member'),
  ('SEED-UC3M-02','SEED-R-14','member'),
  ('SEED-UC3M-03','SEED-R-15','director')
) AS m(group_ext, researcher_ext, role)
JOIN research_group rg ON rg.external_id = m.group_ext
JOIN researcher r      ON r.external_id  = m.researcher_ext
ON CONFLICT (group_id, researcher_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Capacidades (SCRUM-128): 4 en 2 grupos; el resto de grupos no tiene (la variable no aplica).
-- -----------------------------------------------------------------------------
INSERT INTO capability (group_id, name, description, kind, source_url)
SELECT rg.id, c.name, c.description, c.kind, 'https://example.org/seed/capacidad/' || c.slug
FROM (VALUES
  ('SEED-UPV-02','Análisis de calidad de aguas','Laboratorio de análisis físico-químico de agua y sedimentos.','service','agua'),
  ('SEED-UPV-02','Modelos hidrológicos de cuencas',NULL,'technology','hidro'),
  ('SEED-UC3M-02','Consultoría en aprendizaje automático','Desarrollo de modelos de machine learning para empresas.','service','ml'),
  ('SEED-UC3M-02','Clúster de cálculo con GPU',NULL,'infrastructure','gpu')
) AS c(group_ext, name, description, kind, slug)
JOIN research_group rg ON rg.external_id = c.group_ext
ON CONFLICT (group_id, name) DO NOTHING;

COMMIT;
