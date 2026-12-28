"""Traduction EN→FR gratuite et hors ligne avec Argos Translate (aucune clé, aucun quota).
La traduction ne doit JAMAIS faire échouer la collecte : en cas de problème, l'alerte est enregistrée
avec translation_status = 'pending' (texte original affiché) et retraduite lors d'une collecte suivante."""
from __future__ import annotations
import logging, os, re, time

log = logging.getLogger("gpa.translate")


MAX_CHARS = 220          # au-delà, le modèle tronque souvent la fin de la phrase


def _pieces(line: str) -> list[str]:
    """Découpe en phrases (ponctuation occidentale et chinoise/japonaise), puis en morceaux courts."""
    out: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|(?<=[。！？；])", line):
        sentence = sentence.strip()
        while len(sentence) > MAX_CHARS:
            head = sentence[:MAX_CHARS]
            cut = max(head.rfind(c) for c in (";", ",", "，", "、", " "))
            cut = cut + 1 if cut > 40 else MAX_CHARS
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            out.append(sentence)
    return out


class Translator:
    def __init__(self, budget_seconds: float | None = None):
        self._t = None
        self._loaded = False
        self._errors = 0
        self._via: dict = {}          # chinois/japonais -> français, chargés au premier besoin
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

    def _load_via(self, code: str):
        """Argos n'a pas de modèle français direct pour le chinois et le japonais : il enchaîne avec puis anglais-français."""
        if self._via.get(code) is None:
            try:
                import argostranslate.package as pkg
                import argostranslate.translate as tr

                def get():
                    langs = {l.code: l for l in tr.get_installed_languages()}
                    return langs[code].get_translation(langs["en"]) if code in langs and "en" in langs else None

                self._via[code] = get()
                if self._via.get(code) is None:
                    pkg.update_package_index()
                    cand = [p for p in pkg.get_available_packages() if p.from_code == code and p.to_code == "en"]
                    pkg.install_from_path(cand[0].download())
                    self._via[code] = get()
            except Exception as e:  # noqa: BLE001
                log.warning("Traduction (%s) indisponible : %s", code, e)
        return self._via.get(code)

    def available(self) -> bool:
        return not self._broken and self._load() is not None

    def _out_of_budget(self) -> bool:
        if self._start is None:
            self._start = time.monotonic()
            return False
        return time.monotonic() - self._start > self._budget

    def to_french(self, text: str | None, lang: str | None) -> str | None:
        """None si rien à traduire, langue non prise en charge, moteur en panne ou budget de temps épuisé."""
        if not text or (lang or "en") not in ("en", "zh", "ja"):
            return None
        if self._broken or self._out_of_budget():
            return None
        code = lang or "en"
        en_fr = self._load()
        if en_fr is None:
            return None
        steps = [en_fr]
        if code != "en":                       # chinois/japonais : vers l'anglais, puis vers le français
            to_en = self._load_via(code)
            if to_en is None:
                return None
            steps = [to_en, en_fr]
        try:
            for step in steps:                 # on redécoupe en phrases à chaque étape
                text = "\n".join(
                    " ".join(step.translate(p) for p in _pieces(line)) for line in text.split("\n"))
            self._errors = 0
            return text
        except Exception as e:  # noqa: BLE001
            self._errors += 1
            self._broken = self._errors >= 3   # une erreur isolée n'arrête plus toute la traduction
            log.error("Traduction en échec (alerte laissée « pending ») : %s", str(e)[:300])
            return None
