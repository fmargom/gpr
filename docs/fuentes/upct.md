# Ficha de fuente — UPCT · Grupos de investigación (SCRUM-103)

| | |
|---|---|
| **Universidad** | Universidad Politécnica de Cartagena (Cartagena, Región de Murcia) |
| **Portal** | <https://www.upct.es> (Oferta Científica y Tecnológica / grupos de investigación) |
| **Fecha del análisis** | 2026-11-21 |
| **Estado** | **BLOQUEADO por robots.txt**: no se implementa el conector |

## robots.txt

`https://www.upct.es/robots.txt` (consultado el 2026-11-21) contiene, entre otras, estas reglas:

```
User-agent: ClaudeBot
Disallow: /

User-agent: anthropic-ai
Disallow: /

User-agent: Claude-Web
Disallow: /

User-Agent:  crawl
Disallow: /

User-Agent:  spider
Disallow: /

User-agent: Scrapy
Disallow: /
```

El bloque `User-agent: *` solo prohíbe rutas concretas (actas, ficheros de RR. HH., `/js/`, `/*mde*`…),
así que, técnicamente, `PoliteClient` no bloquearía el User-Agent `GPR-research-bot`.
Sin embargo, la UPCT **prohíbe expresamente que los agentes de Anthropic/Claude accedan a todo el sitio**,
y este conector lo estaba desarrollando un agente Claude. Respetamos esa decisión:

- No se ha descargado ninguna página del portal (solo `robots.txt`).
- No hay extractor, parser ni fixtures, y `"UPCT"` no se registra en el pipeline.

## Próximos pasos posibles (los decide el equipo)

1. Pedir permiso a la UPCT (OTRI / Servicio de Investigación) o un volcado de los datos de sus grupos.
2. Usar una fuente abierta alternativa en otro dominio, con otra política, revisando antes su robots.txt.
3. Si el equipo decide desarrollarlo sin agentes Claude, revisar otra vez el robots.txt y el aviso legal.
