"""Comprobación post-despliegue y calentamiento de servicios (SCRUM-74, SCRUM-20).

    uv run python scripts/smoke.py            # Prod
    uv run python scripts/smoke.py --env dev  # Dev

1. Despierta el backend de Render (plan free: ~30–60 s tras 15 min sin tráfico) y el frontend.
2. Comprueba /health (BD, LLM y embeddings), /search (léxica e híbrida), /chat (modo llm, recomendaciones con
   fuente, desglose y evidencia), /report (secciones y gráficas), CORS y las páginas del frontend (inicio,
   explorador, asistente, informe y detalle de un grupo real).
Sale con código 1 si algo falla. Solo hace lecturas: no modifica nada.
"""

from __future__ import annotations

import argparse
import sys
import time

import httpx

ENVS = {
    "prod": ("https://gpr-api-prod.onrender.com", "https://gpr-plum.vercel.app"),
    "dev": ("https://gpr-api-dev.onrender.com", "https://gpr-git-develop-ordantis-8590s-projects.vercel.app"),
}
CHAT_QUERY = "Busco grupos de ciencia de datos aplicada a la aviación"
# Con perfil suficiente (SCRUM-82), /chat devuelve report_request y se puede pedir el informe
PROFILE_QUERY = (
    "Soy ingeniera informática, sé Python y aprendizaje automático, vivo en Valencia y quiero hacer un "
    "doctorado en ciencia de datos aplicada a la aviación"
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", choices=ENVS, default="prod")
    args = ap.parse_args(argv)
    api, web = ENVS[args.env]
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"{'OK ' if ok else 'ERR'}  {name}{f' — {detail}' if detail else ''}")
        if not ok:
            failures.append(name)

    with httpx.Client(timeout=120, follow_redirects=True) as c:
        t = time.monotonic()
        try:
            health = c.get(f"{api}/health").json()
        except Exception as exc:  # noqa: BLE001
            check("backend /health", False, f"{type(exc).__name__}: {exc}")
            return 1
        check("backend despierto", True, f"{time.monotonic() - t:.1f} s")
        check("/health db", health.get("db") == "ok", str(health))
        check("/health llm", health.get("llm") == "configured", f"env={health.get('env')}")
        for _ in range(30):  # el modelo de embeddings se carga en segundo plano al arrancar
            if health.get("embeddings") != "loading":
                break
            time.sleep(1)
            health = c.get(f"{api}/health").json()
        check("/health embeddings", health.get("embeddings") == "ready", str(health.get("embeddings")))

        r = c.get(f"{api}/search", params={"q": "teledetección incendios", "limit": 3})
        check("/search", r.status_code == 200 and r.json()["total"] > 0, f"total={r.json().get('total')}")

        r = c.get(f"{api}/search", params={"q": "satellite remote sensing of wildfires", "mode": "hybrid", "limit": 3})
        check(
            "/search híbrida",
            r.status_code == 200 and r.json().get("mode") == "hybrid" and r.json()["total"] > 0,
            f"mode={r.json().get('mode')}, total={r.json().get('total')}",
        )

        t = time.monotonic()
        r = c.post(f"{api}/chat", json={"messages": [{"role": "user", "content": CHAT_QUERY}]}, headers={"Origin": web})
        body = r.json() if r.status_code == 200 else {}
        recs = body.get("recommendations", [])
        check(
            "/chat",
            r.status_code == 200 and body.get("mode") == "llm" and len(recs) > 0,
            f"{time.monotonic() - t:.1f} s, mode={body.get('mode')}, {len(recs)} tarjetas",
        )
        check("/chat fuentes", bool(recs) and all(x["official_url"].startswith("https://") for x in recs))
        check("CORS frontend", r.headers.get("access-control-allow-origin") == web)
        check(
            "/chat desglose y evidencia",
            bool(recs) and all(x.get("contributions") and x.get("evidence", {}).get("source_url") for x in recs),
        )

        t = time.monotonic()
        r = c.post(f"{api}/chat", json={"messages": [{"role": "user", "content": PROFILE_QUERY}]})
        body = r.json() if r.status_code == 200 else {}
        request = body.get("report_request")
        check("/chat informe listo", bool(request), f"missing={body.get('missing_fields')}, mode={body.get('mode')}")
        if request:
            r = c.post(f"{api}/report", json=request)
            rep = r.json() if r.status_code == 200 else {}
            alts = rep.get("alternatives", [])
            check(
                "/report",
                r.status_code == 200
                and rep.get("status") == "ok"
                and len(rep.get("sections", [])) == 6
                and len(alts) > 0,
                f"{time.monotonic() - t:.1f} s, relato={rep.get('traceability', {}).get('narrative')}, "
                f"{len(alts)} alternativas",
            )
            charts = rep.get("charts", {})
            check(
                "/report gráficas",
                [g["group_id"] for g in charts.get("affinity", {}).get("groups", [])] == [a["group_id"] for a in alts]
                and any(u["groups"] for u in charts.get("map", {}).get("universities", [])),
            )

        for path in ("/", "/explorar?q=robotica", "/chat", "/informe", "/universidades", "/comparar", "/mapa"):
            p = c.get(f"{web}{path}")
            check(f"web {path}", p.status_code == 200)
        if recs:
            p = c.get(f"{web}/grupos/{recs[0]['group_id']}")
            check(
                "web /grupos/[id]", p.status_code == 200 and recs[0]["group_name"][:20] in p.text, recs[0]["group_name"]
            )

    print(f"\n{'Todo correcto' if not failures else f'{len(failures)} fallo(s): ' + ', '.join(failures)} ({args.env})")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
