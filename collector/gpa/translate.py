"""Traduction EN→FR gratuite et hors ligne avec Argos Translate (aucune clé, aucun quota).
Si le modèle est indisponible, la traduction reste « pending » et sera retentée à la collecte suivante."""
from __future__ import annotations
import logging, re

log = logging.getLogger("gpa.translate")


class Translator:
    def __init__(self):
        self._t = None
        self._loaded = False

    def _load(self):
        if self._loaded:
            return self._t
        self._loaded = True
        try:
            import argostranslate.package as pkg
            import argostranslate.translate as tr

            def get():
                langs = {l.code: l for l in tr.get_installed_languages()}
                if "en" in langs and "fr" in langs:
                    return langs["en"].get_translation(langs["fr"])
                return None

            self._t = get()
            if self._t is None:
                pkg.update_package_index()
                cand = [p for p in pkg.get_available_packages() if p.from_code == "en" and p.to_code == "fr"]
                pkg.install_from_path(cand[0].download())
                self._t = get()
        except Exception as e:  # noqa: BLE001
            log.warning("Traduction indisponible : %s", e)
            self._t = None
        return self._t

    def available(self) -> bool:
        return self._load() is not None

    def to_french(self, text: str | None, lang: str | None) -> str | None:
        """None si rien à traduire, langue non prise en charge ou moteur indisponible."""
        if not text or (lang or "en") != "en":
            return None
        t = self._load()
        if t is None:
            return None
        out = []
        for para in text.split("\n"):
            if not para.strip():
                out.append(para)
                continue
            sentences = re.split(r"(?<=[.!?])\s+", para)
            out.append(" ".join(t.translate(s) for s in sentences if s.strip()))
        return "\n".join(out)
