"""Scraping inicial único (SCRUM-35, paso 1).

Ejecuta los conectores y guarda la salida cruda (un GroupRecord por línea) en
`data/raw/<fecha>/<UNIV>.jsonl`, más `scrape_manifest.json` con recuentos y errores.

    uv run python -m pipeline.scrape                  # las 3 universidades
    uv run python -m pipeline.scrape --only UV --limit 5
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, date, datetime
from pathlib import Path

from connectors.base import get_connector, registry
from connectors.http import USER_AGENT, PoliteClient

ROOT = Path(__file__).resolve().parents[1]
CODES = tuple(registry())  # conectores descubiertos en connectors/<code>/ (SCRUM-126)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", choices=CODES, default=list(CODES))
    ap.add_argument("--limit", type=int, default=None, help="máximo de grupos por universidad (pruebas)")
    ap.add_argument("--date", default=date.today().isoformat(), help="carpeta de salida (por defecto hoy)")
    ap.add_argument("--min-interval", type=float, default=1.0, help="segundos entre peticiones al mismo host")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out_dir = ROOT / "data" / "raw" / args.date
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = ROOT / "data" / "cache" / args.date  # HTML descargado (no se versiona)

    manifest_path = out_dir / "scrape_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"universities": {}}
    manifest.update({"user_agent": USER_AGENT, "date": args.date})

    with PoliteClient(min_interval=args.min_interval, cache_dir=cache) as client:
        for code in args.only:
            t0 = time.monotonic()
            conn = get_connector(code, client)
            n_lines = n_people = 0
            with (out_dir / f"{code}.jsonl").open("w", encoding="utf-8") as fh:
                for rec in conn.run(limit=args.limit):
                    fh.write(rec.model_dump_json() + "\n")
                    n_lines += len(rec.lines)
                    n_people += len(rec.researchers)
            manifest["universities"][code] = {
                "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "duration_s": round(time.monotonic() - t0, 1),
                "discovered": conn.stats.discovered,
                "groups": conn.stats.ok,
                "lines": n_lines,
                "memberships": n_people,
                "errors": conn.stats.errors,
                "limit": args.limit,
            }
            logging.info("[%s] %s", code, manifest["universities"][code])
        manifest["http_requests"] = manifest.get("http_requests", 0) + client.requests_made

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
