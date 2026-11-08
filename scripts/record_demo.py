"""Graba el vídeo de respaldo de la demo (SCRUM-20) sobre Prod con Playwright.

    uv run --with playwright python scripts/record_demo.py [--env prod] [--out docs/demo]

Recorre el guion de docs/gestion/sprint-review-1.md: inicio → explorador con filtro → asistente
(consulta + seguimiento) → detalle de grupo → volver (la conversación se conserva). Calienta antes
los servicios con scripts/smoke.py. Usa el Chromium de Playwright; con `--browser` se puede indicar
otro ejecutable (p. ej. el de una versión ya descargada).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITES = {"prod": "https://gpr-plum.vercel.app", "dev": "https://gpr-git-develop-ordantis-8590s-projects.vercel.app"}

EXPLORER_QUERY = "robótica"
CHAT_QUERY = "Busco grupos que apliquen ciencia de datos a la aviación"
CHAT_QUERY_2 = "Teledetección por satélite para prevenir incendios forestales"
FOLLOW_UP = "¿Y solo de la UPV?"


def pause(page: Page, seconds: float) -> None:
    page.wait_for_timeout(int(seconds * 1000))


def ask(page: Page, text: str) -> None:
    box = page.locator("textarea")
    box.click()
    box.type(text, delay=35)
    n = page.get_by_role("link", name="Ver detalle →").count()
    page.locator("form button[type=submit]").last.click()
    # Espera a que aparezcan tarjetas nuevas (respuesta del asistente: ~4 s; con arranque en frío, más)
    page.wait_for_function(
        "n => Array.from(document.querySelectorAll('a')).filter(a => a.textContent.includes('Ver detalle')).length > n",
        arg=n,
        timeout=120_000,
    )
    pause(page, 1.5)


def run(site: str, out: Path, browser: str | None) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "_tmp"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=browser) if browser else p.chromium.launch()
        ctx = b.new_context(
            viewport={"width": 1280, "height": 800},
            record_video_dir=str(tmp),
            record_video_size={"width": 1280, "height": 800},
            locale="es-ES",
        )
        page = ctx.new_page()

        # 1. Inicio y explorador con filtro
        page.goto(site)
        pause(page, 2.5)
        search = page.get_by_placeholder("¿Qué te gustaría investigar?", exact=False)
        search.click()
        search.type(EXPLORER_QUERY, delay=60)
        search.press("Enter")
        page.wait_for_url("**/explorar**")
        page.get_by_text("Ver detalle", exact=False).first.wait_for(timeout=120_000)
        pause(page, 2.5)
        page.get_by_label("UV", exact=True).click()  # filtro de universidad (etiqueta = código)
        pause(page, 3)

        # 2. Asistente: consulta multilingüe (fichas de la UC3M en inglés)
        page.goto(f"{site}/chat")
        pause(page, 1.5)
        ask(page, CHAT_QUERY)
        page.mouse.wheel(0, 500)
        pause(page, 5)

        # 3. Nueva consulta y pregunta de seguimiento (filtro de universidad por contexto)
        ask(page, CHAT_QUERY_2)
        page.mouse.wheel(0, 600)
        pause(page, 4)
        ask(page, FOLLOW_UP)
        page.mouse.wheel(0, 600)
        pause(page, 4)

        # 4. Detalle de grupo y volver: la conversación se conserva
        page.get_by_role("link", name="Ver detalle →").last.click()
        page.wait_for_url("**/grupos/**")
        pause(page, 3)
        page.mouse.wheel(0, 700)
        pause(page, 3)
        page.go_back()
        pause(page, 3)

        video = page.video.path()
        ctx.close()
        b.close()

    webm = out / "demo-sprint1.webm"
    shutil.move(video, webm)
    shutil.rmtree(tmp, ignore_errors=True)
    if not shutil.which("ffmpeg"):
        return webm
    # MP4 (H.264): se reproduce en cualquier equipo y ocupa menos en el repositorio
    mp4 = out / "demo-sprint1.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(webm), "-c:v", "libx264", "-crf", "26", "-preset", "slow",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(mp4)],
        check=True,
    )  # fmt: skip
    webm.unlink()
    return mp4


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", choices=SITES, default="prod")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "demo")
    ap.add_argument("--browser", help="ruta a un ejecutable de Chromium/Chrome (opcional)")
    args = ap.parse_args(argv)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "smoke.py"), "--env", args.env], check=True)
    path = run(SITES[args.env], args.out, args.browser)
    print(f"Vídeo: {path} ({path.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
