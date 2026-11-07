"""Limpieza de texto y detección de idioma (SCRUM-38).

- Quita restos de HTML y entidades, normaliza Unicode (NFC) y espacios.
- Arregla puntuación de las fuentes ("texto.. " -> "texto.", " ." -> ".").
- Detecta el idioma (es / ca / en) de descripciones y líneas.
"""

from __future__ import annotations

import html
import re
import unicodedata

from bs4 import BeautifulSoup
from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 0  # resultados deterministas

ALLOWED_LANGS = ("es", "ca", "en")
_TAG_RE = re.compile(r"<[^>]+>")


def has_html(text: str | None) -> bool:
    return bool(text) and bool(_TAG_RE.search(text))


def clean_text(text: str | None) -> str | None:
    if text is None:
        return None
    if "<" in text and _TAG_RE.search(text):
        text = BeautifulSoup(text, "lxml").get_text(" ")
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    text = text.replace(" ", " ").replace("​", "")
    text = " ".join(text.split())
    text = re.sub(r"\s+([.,;:])", r"\1", text)  # "foo ." -> "foo."
    text = re.sub(r"(?<!\.)\.\.(?!\.)", ".", text)  # "foo.." -> "foo." (respeta "...")
    return text or None


def pretty_name(name: str) -> str:
    """'GIRBES JUAN, VICENT' -> 'Girbes Juan, Vicent'. Los nombres en mayúsculas/minúsculas mixtas no se tocan."""
    name = clean_text(name) or ""
    if name.isupper():
        name = " ".join(w.capitalize() if not w.startswith("(") else w for w in name.lower().split())
        name = re.sub(r"\b(De|Del|La|Las|Los|Y|I|D')\b", lambda m: m.group(0).lower(), name)
        name = name[0].upper() + name[1:] if name else name
    return name


def normalize_person_name(name: str) -> str:
    """Clave de identidad: minúsculas, sin acentos ni puntuación (ver modelo de datos)."""
    s = unicodedata.normalize("NFKD", name.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z, ]", " ", s)
    return " ".join(s.split())


def detect_language(text: str | None, *, min_chars: int = 25) -> str | None:
    """Idioma entre es/ca/en, o None si el texto es demasiado corto o ambiguo."""
    if not text or len(text) < min_chars:
        return None
    try:
        candidates = detect_langs(text)
    except LangDetectException:
        return None
    for cand in candidates:  # ordenados por probabilidad
        if cand.lang in ALLOWED_LANGS and cand.prob >= 0.5:
            return cand.lang
    return None
