"""Traduction EN→FR gratuite et hors ligne avec Argos Translate (aucune clé, aucun quota).
La traduction ne doit JAMAIS faire échouer la collecte : en cas de problème, l'alerte est enregistrée
avec translation_status = 'pending' (texte original affiché) et retraduite lors d'une collecte suivante."""
from __future__ import annotations
import logging, os, re, time

log = logging.getLogger("gpa.translate")


class Translator:
    def __init__(self, budget_seconds: float | None = None):
        self._t = None
        self._loaded = False
        self._zh = None               # chinois -> français, chargé au premier besoin
        self._broken = False          # coupe-circuit : après une erreur, on n'essaie plus pendant ce lancement
        self._start: float | None = None
        self._budget = (float(os.environ.get("TRANSLATE_BUDGET_SECONDS", "1800"))
                        if budget_seconds is None else budget_seconds)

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

    def _load_zh(self):
        """Argos n'a pas de modèle chinois-français direct : il enchaîne chinois-anglais puis anglais-français."""
        if self._zh is None:
            try:
                import argostranslate.package as pkg
                import argostranslate.translate as tr

                def get():
                    langs = {l.code: l for l in tr.get_installed_languages()}
                    return langs["zh"].get_translation(langs["fr"]) if "zh" in langs and "fr" in langs else None

                self._zh = get()
                if self._zh is None:
                    pkg.update_package_index()
                    cand = [p for p in pkg.get_available_packages() if p.from_code == "zh" and p.to_code == "en"]
                    pkg.install_from_path(cand[0].download())
                    self._zh = get()
            except Exception as e:  # noqa: BLE001
                log.warning("Traduction du chinois indisponible : %s", e)
        return self._zh

    def available(self) -> bool:
        return not self._broken and self._load() is not None

    def _out_of_budget(self) -> bool:
        if self._start is None:
            self._start = time.monotonic()
            return False
        return time.monotonic() - self._start > self._budget

    def to_french(self, text: str | None, lang: str | None) -> str | None:
        """None si rien à traduire, langue non prise en charge, moteur en panne ou budget de temps épuisé."""
        if not text or (lang or "en") not in ("en", "zh"):
            return None
        if self._broken or self._out_of_budget():
            return None
        t = self._load()
        if lang == "zh" and t is not None:
            t = self._load_zh()
        if t is None:
            return None
        try:
            out = []
            for para in text.split("\n"):
                if not para.strip():
                    out.append(para)
                    continue
                sentences = re.split(r"(?<=[.!?])\s+", para)
                out.append(" ".join(t.translate(s) for s in sentences if s.strip()))
            return "\n".join(out)
        except Exception as e:  # noqa: BLE001
            log.error("Traduction en échec, désactivée pour ce lancement (alertes laissées « pending ») : %s",
                      str(e)[:300])
            self._broken = True
            return None
