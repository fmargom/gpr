"""ETL programado y robusto (SCRUM-113): un único punto de entrada para todo el pipeline de datos.

    uv run python -m pipeline.etl                         # todas las etapas
    uv run python -m pipeline.etl --only opportunities    # solo oportunidades (cron diario)
    uv run python -m pipeline.etl --skip scrape openalex  # todo menos esas etapas
    uv run python -m pipeline.etl --list                  # etapas y conectores habilitados

Etapas, en orden: scrape -> quality -> dataset -> units -> load -> enrich -> openalex -> cordis ->
opportunities -> affinity. Cada etapa ejecuta los módulos existentes (`python -m pipeline.…`) en un
subproceso; si una falla se registra y se sigue con las demás. Al final se escribe un resumen JSON en
`data/runs/<fecha>.json` (no se versiona). El código de salida es 1 solo si falla una etapa crítica
(scrape no lo es: si cae una fuente se sigue con las demás). Un fichero de bloqueo
(`data/runs/etl.lock`) evita ejecuciones solapadas.

Conectores: se ejecutan los descubiertos en `connectors/` salvo los bloqueados (BLOCKED, ver
docs/fuentes), los que declaren `enabled = False` en su clase y los listados en la variable de
entorno `ETL_DISABLED_CONNECTORS` (separados por comas) o en `--disable`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = ROOT / "data" / "runs"
log = logging.getLogger("etl")

# Fuentes bloqueadas por sus condiciones de uso / robots / WAF (docs/fuentes): nunca se ejecutan.
BLOCKED = frozenset({"UCLM", "UPCT", "EURAXESS"})

# Un "runner" ejecuta un comando y devuelve (código de salida, últimas líneas de salida).
Runner = Callable[[list[str]], tuple[int, str]]


@dataclass
class Stage:
    name: str
    commands: Callable[[argparse.Namespace], list[list[str]]]
    critical: bool = False
    needs_db: bool = False
    # Si True, cada comando es independiente (una fuente): se sigue aunque falle uno.
    per_source: bool = False


@dataclass
class StageResult:
    name: str
    status: str  # ok | failed | partial | skipped
    critical: bool
    duration_s: float = 0.0
    commands: int = 0
    errors: list[str] = field(default_factory=list)
    note: str | None = None


# ----------------------------------------------------------------------------- conectores


def enabled_connectors(disabled: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]:
    """Devuelve (habilitados, {código: motivo} de los excluidos)."""
    from connectors.base import registry

    off = {c.strip().upper() for c in disabled if c.strip()}
    off |= {c.strip().upper() for c in os.environ.get("ETL_DISABLED_CONNECTORS", "").split(",") if c.strip()}
    enabled, excluded = [], {}
    for code, cls in registry().items():
        if code in BLOCKED:
            excluded[code] = "bloqueado (docs/fuentes)"
        elif not getattr(cls, "enabled", True):
            excluded[code] = "enabled=False"
        elif code in off:
            excluded[code] = "deshabilitado por configuración"
        else:
            enabled.append(code)
    return enabled, excluded


# ----------------------------------------------------------------------------- etapas


def _py(module: str, *args: str) -> list[str]:
    return [sys.executable, "-m", module, *args]


def _db(a: argparse.Namespace) -> list[str]:
    return ["--database-url", a.database_url] if a.database_url else []


def _affinity(a: argparse.Namespace) -> list[list[str]]:
    # Aún no existe un precálculo de afinidad (se calcula al vuelo en backend/app/recommend.py).
    # Cuando exista `pipeline/affinity.py`, esta etapa lo ejecutará sin más cambios.
    if importlib.util.find_spec("pipeline.affinity") is None:
        return []
    return [_py("pipeline.affinity", *_db(a))]


STAGES: list[Stage] = [
    Stage(
        "scrape",
        lambda a: [_py("pipeline.scrape", "--date", a.date, "--only", c) for c in a.connectors],
        per_source=True,
    ),
    Stage("dataset", lambda a: [_py("pipeline.build_dataset", "--date", a.date)], critical=True),
    Stage("quality", lambda a: [_py("pipeline.quality", "--date", a.date)]),
    Stage("units", lambda a: [_py("pipeline.units")]),  # SCRUM-137: organigramas -> data/units/*.csv
    Stage("load", lambda a: [_py("pipeline.load", "--date", a.date, *_db(a))], critical=True, needs_db=True),
    Stage(
        "enrich",
        lambda a: [
            _py("pipeline.dedupe", *_db(a), "--apply"),
            _py("pipeline.embed", *_db(a)),
            _py("pipeline.sdg", *_db(a), "--apply"),
        ],
        critical=True,
        needs_db=True,
    ),
    Stage(
        "openalex",
        lambda a: [
            _py("pipeline.enrich_openalex", "--date", a.date),
            _py("pipeline.load_publications", "--date", a.date, *_db(a)),
        ],
        needs_db=True,
    ),
    Stage(
        "cordis",
        lambda a: [
            _py("pipeline.enrich_cordis", "--date", a.date),
            _py("pipeline.cordis_load", "--date", a.date, *_db(a)),
        ],
        needs_db=True,
    ),
    Stage(
        "opportunities",
        lambda a: [
            _py("pipeline.opportunities.aei"),
            _py("pipeline.opportunities.bdns"),
            _py("pipeline.opportunities.load", "--date", date.today().isoformat(), *_db(a)),
        ],
        needs_db=True,
        per_source=True,
    ),
    Stage("affinity", _affinity, needs_db=True),
]
STAGE_NAMES = [s.name for s in STAGES]


def subprocess_runner(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
    )
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-5:])
    return proc.returncode, tail


def _label(cmd: list[str]) -> str:
    """Comando legible y sin la URL de la base de datos (no se filtran secretos al resumen)."""
    out, skip = [], False
    for part in cmd[2:] if cmd[:1] == [sys.executable] else cmd:
        if skip:
            out.append("***")
            skip = False
            continue
        out.append(part)
        skip = part == "--database-url"
    return " ".join(out)


def run_stage(stage: Stage, args: argparse.Namespace, runner: Runner) -> StageResult:
    res = StageResult(stage.name, "ok", stage.critical)
    if stage.needs_db and not args.database_url:
        res.status, res.note = "skipped", "sin DATABASE_URL"
        return res
    cmds = stage.commands(args)
    if not cmds:
        res.status, res.note = "skipped", "nada que ejecutar"
        return res
    t0 = time.monotonic()
    failed = 0
    for cmd in cmds:
        res.commands += 1
        log.info("[%s] %s", stage.name, _label(cmd))
        try:
            code, tail = runner(cmd)
        except Exception as exc:  # noqa: BLE001 - una etapa nunca tumba el ETL
            code, tail = -1, repr(exc)
        if code != 0:
            failed += 1
            res.errors.append(f"{_label(cmd)} -> exit {code}: {tail}"[-2000:])
            log.error("[%s] falló (exit %s)", stage.name, code)
            if not stage.per_source:
                break
    res.duration_s = round(time.monotonic() - t0, 1)
    if failed:
        res.status = "failed" if failed == len(cmds) or not stage.per_source else "partial"
    return res


# ----------------------------------------------------------------------------- bloqueo


class LockError(RuntimeError):
    pass


class RunLock:
    """Fichero de bloqueo con el PID; un bloqueo de más de `stale_s` segundos se considera huérfano."""

    def __init__(self, path: Path, stale_s: float = 6 * 3600):
        self.path, self.stale_s = path, stale_s

    def __enter__(self) -> RunLock:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and time.time() - self.path.stat().st_mtime > self.stale_s:
            log.warning("Bloqueo huérfano %s: se elimina", self.path)
            self.path.unlink(missing_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as exc:
            raise LockError(f"Ya hay un ETL en marcha ({self.path}: {self.path.read_text().strip()})") from exc
        with os.fdopen(fd, "w") as fh:
            fh.write(f"pid={os.getpid()} started={datetime.now(UTC).isoformat(timespec='seconds')}\n")
        return self

    def __exit__(self, *exc: object) -> None:
        self.path.unlink(missing_ok=True)


# ----------------------------------------------------------------------------- principal


def select_stages(only: Sequence[str] | None, skip: Sequence[str] | None) -> list[Stage]:
    chosen = [s for s in STAGES if (not only or s.name in only) and s.name not in (skip or ())]
    return chosen


def run(args: argparse.Namespace, runner: Runner = subprocess_runner, runs_dir: Path = RUNS_DIR) -> tuple[int, dict]:
    started = datetime.now(UTC)
    enabled, excluded = enabled_connectors(args.disable or ())
    args.connectors = enabled
    results: list[StageResult] = []
    with RunLock(runs_dir / "etl.lock"):
        for stage in select_stages(args.only, args.skip):
            log.info("== Etapa %s ==", stage.name)
            results.append(run_stage(stage, args, runner))
    critical_failed = [r.name for r in results if r.critical and r.status == "failed"]
    summary = {
        "date": args.date,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "connectors": {"enabled": enabled, "excluded": excluded},
        "stages": [asdict(r) for r in results],
        "counts": {s: sum(r.status == s for r in results) for s in ("ok", "partial", "failed", "skipped")},
        "critical_failed": critical_failed,
        "exit_code": 1 if critical_failed else 0,
    }
    runs_dir.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y-%m-%dT%H%M%SZ")
    out = runs_dir / f"{stamp}.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (runs_dir / "latest.json").write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
    summary["summary_path"] = str(out)
    return summary["exit_code"], summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=STAGE_NAMES, help="ejecuta solo estas etapas")
    ap.add_argument("--skip", nargs="+", choices=STAGE_NAMES, default=[], help="omite estas etapas")
    ap.add_argument(
        "--disable", nargs="+", default=[], help="conectores a no ejecutar (además de ETL_DISABLED_CONNECTORS)"
    )
    ap.add_argument("--date", default=date.today().isoformat(), help="carpeta de data/raw y data/dataset")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--list", action="store_true", help="muestra etapas y conectores y sale")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    if args.list:
        enabled, excluded = enabled_connectors(args.disable)
        for s in select_stages(args.only, args.skip):
            print(f"{s.name:14} {'crítica' if s.critical else ''}")
        print("Conectores habilitados:", ", ".join(enabled) or "-")
        for code, why in excluded.items():
            print(f"  excluido {code}: {why}")
        return 0
    try:
        code, summary = run(args)
    except LockError as exc:
        log.error("%s", exc)
        return 2
    for st in summary["stages"]:
        log.info("%-14s %-8s %6.1fs %s", st["name"], st["status"], st["duration_s"], st["note"] or "")
    log.info("Resumen: %s (exit %d)", summary["summary_path"], code)
    return code


if __name__ == "__main__":
    sys.exit(main())
