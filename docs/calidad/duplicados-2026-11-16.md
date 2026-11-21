# Duplicados y líneas sin texto útil — 2026-11-16 (SCRUM-39)

Generado con `uv run python -m pipeline.dedupe`. Reglas y criterio: [deduplicacion.md](deduplicacion.md).

Registros analizados: 654 grupos, 4534 investigadores, 3780 líneas.

| Regla | Qué detecta | Casos | Tratamiento |
|---|---|---|---|
| G1 | Grupos duplicados en la misma universidad | 0 | `duplicate_of` |
| G2 | Mismo nombre de grupo en universidades distintas | 0 | Solo informe |
| R1 | Investigadores con el mismo ORCID (0 con ORCID) | 0 | `duplicate_of` |
| R2 | Mismo investigador con el nombre en otro orden (misma universidad) | 7 | `duplicate_of` |
| R3 | Mismo nombre en universidades distintas | 5 | Solo informe |
| L1 | Líneas sin texto útil | 1 | `quality_flags`: `empty` |
| L2 | Descripción de relleno | 8 | `placeholder_description` |
| L3 | Descripción repetida dentro del grupo | 10 | `repeated_description` |

Nombres de línea que se repiten en grupos distintos: 21. No se marcan: dos grupos pueden trabajar la misma línea («Inteligencia artificial»).

**Marcas escritas en la base de datos:** 0 grupos, 7 investigadores y 19 líneas.

## R2 · Investigadores: mismo nombre en otro orden, misma universidad

- Se conserva «Cabrales Goitia, Antonio» (UC3M, id 1707); duplicado: «Antonio Cabrales Goitia» (UC3M, id 3517)
- Se conserva «de la Vega Justribó, Bárbara» (UC3M, id 2324); duplicado: «Vega Justribó, Bárbara De La» (UC3M, id 2514)
- Se conserva «Ramos Ordoño, Adrià» (UV, id 3719); duplicado: «Adrià Ramos Ordoño -» (UV, id 3721)
- Se conserva «Antonio Garcia Gómez» (UV, id 4053); duplicado: «García Gómez, Antonio» (UV, id 4254)
- Se conserva «Monika Bednarek» (UV, id 4102); duplicado: «Bednarek, Monika» (UV, id 4252)
- Se conserva «Helen Caple» (UV, id 4103); duplicado: «Caple, Helen» (UV, id 4253)
- Se conserva «Herbeck, Peter.» (UV, id 4229); duplicado: «Peter Herbeck» (UV, id 4330)

## R3 · Mismo nombre en universidades distintas (no se marca)

- «Sánchez Sánchez, Ángel» (UC3M, id 1473); «Ángel Sánchez Sánchez» (UV, id 4443)
- «Cebada Romero, Alicia» (UC3M, id 2270); «Alicia Cebada Romero» (UV, id 4079)
- «García González, Guillermo» (UC3M, id 2588); «Guillermo García González» (UV, id 4046)
- «García Osma, Beatriz» (UC3M, id 2744); «Beatriz García Osma» (UV, id 4444)
- «Martínez Fernández, Paloma» (UC3M, id 2936); «Martínez Fernández, Paloma» (UV, id 4072)

## L1 · Líneas sin texto útil

- «·» — MITCOM – Methods, Innovation, and Theories in Communication Research Group (UC3M)

## L2 · Descripción de relleno

- «Investigació sobre entrenament i millora funcional en l'adult major» — Unitat d'Investigació en Rendiment Físic i Esportiu (UV)
- «Investigació en gestió i qualitat en els serveis esportius» — Unitat d'Investigació en Rendiment Físic i Esportiu (UV)
- «Biomecànica aplicada a l'esport» — Unitat d'Investigació en Rendiment Físic i Esportiu (UV)
- «Seqüenciació Massiva de Cloroplasts de Plantes Vasculars» — Grup d'Investigació en Simbiosi, Diversitat i Evolució en Líquens i Plantes: Biotecnologia i Innovació (UV)
- «Biologia Evolutiva de Plantes Mediterrànies» — Grup d'Investigació en Simbiosi, Diversitat i Evolució en Líquens i Plantes: Biotecnologia i Innovació (UV)
- «Microbiomes (Bacteris i Llevats) en Talos de Líquens: Aplicacions Biotecnològiques» — Grup d'Investigació en Simbiosi, Diversitat i Evolució en Líquens i Plantes: Biotecnologia i Innovació (UV)
- «Bioindicació de contaminació atmosfèrica, la detecció de zones de risc mediambiental i conservació d'espais naturals» — Grup d'Investigació en Simbiosi, Diversitat i Evolució en Líquens i Plantes: Biotecnologia i Innovació (UV)
- «Líquens i microalgues: Biodiversitat i Biogeografia. Ecofisiologia. Aplicacions Biotecnològiques» — Grup d'Investigació en Simbiosi, Diversitat i Evolució en Líquens i Plantes: Biotecnologia i Innovació (UV)

## L3 · Descripción repetida dentro del grupo

- «Xarxes socials en l'àmbit sanitari, amb especial referència a zones rurals» — Grup d'Investigació en Unitat de Desenvolupament Rural i Avaluació de Politiques Públiques (UV)
- «Vulnerabilitats, exclusió social i (nova) pobresa en medi rural» — Grup d'Investigació en Unitat de Desenvolupament Rural i Avaluació de Politiques Públiques (UV)
- «Regulació epigenètica en la fisiopatologia de les malalties rares» — Grup d'Investigació en Fisiopatologia Cel·lular i Orgànica de l'Estrès Oxidatiu i les Malalties Rares (UV)
- «Estudi de l´estrés oxidatiu i els mecanismes de reparació de l´ADN en diferents síndromes progeroides i genodermatosis» — Grup d'Investigació en Fisiopatologia Cel·lular i Orgànica de l'Estrès Oxidatiu i les Malalties Rares (UV)
- «Neurociència Visual» — Grup d'Investigació en Processament de Senyals i Imatges (UV)
- «Processament d'imatges» — Grup d'Investigació en Processament de Senyals i Imatges (UV)
- «Imatge, poder i religió» — Grup d'Investigació en Estudis de Cultura Visual (UV)
- «Festa, cerimonia i ritual» — Grup d'Investigació en Estudis de Cultura Visual (UV)
- «Binge Drinking (sol o en policonsum amb THC): memòria i resposta d'estrés» — Grup d'Investigació en Consum Intensiu d'Alcohol (Sol o en Policonsum amb Cànnabis): Memòria i Resposta d'Estrès (UV)
- «Binge Drinking (sol o en policonsum amb THC): memòria i resposta d'estrès» — Grup d'Investigació en Consum Intensiu d'Alcohol (Sol o en Policonsum amb Cànnabis): Memòria i Resposta d'Estrès (UV)
