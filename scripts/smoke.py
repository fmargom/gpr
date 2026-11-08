"""Comprobación post-despliegue y calentamiento de servicios (SCRUM-74, SCRUM-20).

    uv run python scripts/smoke.py            # Prod
    uv run python scripts/smoke.py --env dev  # Dev

1. Despierta el backend de Render (plan free: ~30–60 s tras 15 min sin tráfico) y el frontend.
2. Comprueba /health (BD y LLM), /search, /chat (modo llm, recomendaciones con fuente), CORS y las
   páginas del frontend (inicio, explorador, asistente y detalle de un grupo real).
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

        r = c.get(f"{api}/search", params={"q": "teledetección incendios", "limit": 3})
        check("/search", r.status_code == 200 and r.json()["total"] > 0, f"total={r.json().get('total')}")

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

        for path in ("/", "/explorar?q=robotica", "/chat"):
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
