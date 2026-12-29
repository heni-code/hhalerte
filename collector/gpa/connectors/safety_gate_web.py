"""Safety Gate, dernières alertes du site public (y compris les publications immédiates, hors vendredi).
API utilisée par le site lui-même, non documentée : elle peut changer sans préavis.
Même identifiant (source_id + numéro d'alerte) que le connecteur XML : pas de doublons.
Source : Safety Gate, https://ec.europa.eu/safety-gate-alerts © Union européenne."""
from __future__ import annotations
import logging, time
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .safety_gate import COUNTRIES, _measure_type, _sector
from ..classify import assess_risk

log = logging.getLogger("gpa.safety_gate")
BASE = "https://ec.europa.eu/safety-gate-alerts"
LIST = BASE + "/public/api/notification/carousel/"
MAX_PAGES = 100


def _version(block: dict | None, lang: str) -> dict:
    for v in (block or {}).get("versions") or []:
        if ((v.get("language") or {}).get("key") or "").lower() == lang:
            return v
    return {}


def _known(v: str | None) -> str | None:
    v = (v or "").strip()
    return None if v.lower() in ("", "unknown", "not specified", "non spécifié", "inconnu") else v


def _join(items: list | None, key: str) -> str | None:
    return ", ".join(x for x in (_known(i.get(key)) for i in items or []) if x) or None


class SafetyGateWebConnector(Connector):
    source_id = "safety_gate"

    def __init__(self, session=None, delay: float = 1.0):
        self.session = session or make_session()
        self.delay = delay

    def _detail(self, nid: int, lang: str) -> dict:
        r = self.session.get(f"{BASE}/public/api/notification/{nid}", params={"language": lang}, timeout=60)
        r.raise_for_status()
        time.sleep(self.delay)
        return r.json()

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        seen: set[int] = set()
        for page in range(MAX_PAGES):
            r = self.session.post(LIST, json={"language": "en", "page": str(page)}, timeout=60)
            r.raise_for_status()
            content = r.json().get("content")
            if content is None:
                raise ValueError("Safety Gate : réponse inattendue (champ « content » absent)")
            fresh = [c for c in content if c["id"] not in seen]
            if not fresh:
                return
            recent = 0
            for item in fresh:
                seen.add(item["id"])
                day = date.fromisoformat(item["publicationDate"][:10])
                if day >= since:
                    recent += 1
                if not since <= day <= until:
                    continue
                en = self._detail(item["id"], "en")
                try:
                    fr = self._detail(item["id"], "fr")
                except Exception as e:  # noqa: BLE001
                    log.warning("Alerte %s : version française indisponible (%s)", item["id"], e)
                    fr = None
                log.info("Safety Gate %s publiée le %s", en.get("reference"), day)
                yield {"en": en, "fr": fr}
            if not recent:          # toute la page est plus ancienne que la période demandée
                return

    def normalize(self, raw: dict) -> dict:
        en, fr = raw["en"], raw.get("fr") or {}
        p, risk_b = en.get("product") or {}, en.get("risk") or {}
        pv, rv = _version(p, "en"), _version(risk_b, "en")
        pf, rf = _version(fr.get("product"), "fr"), _version(fr.get("risk"), "fr")
        name, danger, desc = _known(pv.get("name")), rv.get("riskDescription"), pv.get("description")
        types = " ".join((t.get("name") or "") for t in risk_b.get("riskType") or [])
        category = ((p.get("productCategory") or {}).get("name") or "").replace("_", " ").lower()
        measures = ", ".join((m.get("measureCategory") or {}).get("name", "").replace("_", " ").lower()
                             for m in (en.get("measureTaken") or {}).get("measures") or []) or None
        country = (en.get("country") or {}).get("name") or ""
        level, basis = assess_risk(" ".join(filter(None, [danger, types.lower(), desc])))
        if str((en.get("notificationType") or {}).get("code", "")).startswith("A12"):
            level, basis = "high", "Alerte Safety Gate de type article 12 (risque grave) → élevé, classification indicative"
        photos = sorted(p.get("photos") or [], key=lambda x: not x.get("mainPicture"))
        return {
            "source_record_id": en["reference"],
            "title_original": name, "title_fr": _known(pf.get("name")),
            "product_name": name, "brand": _join(p.get("brands"), "brand"), "manufacturer": None,
            "model": _join(p.get("modelTypes"), "modelType"),
            "country_origin": ((en.get("traceability") or {}).get("countryOrigin") or {}).get("name"),
            "country_published": COUNTRIES.get(country.lower(), country or None),
            "publication_date": en["publicationDate"][:10],
            "sector": _sector(category, f"{name or ''} {desc or ''}"),
            "risk_level": level, "risk_level_basis": basis,
            "hazard_original": danger, "hazard_fr": rf.get("riskDescription"),
            "description_original": desc, "description_fr": pf.get("description"),
            "measure_type": _measure_type(measures), "measure_detail": measures,
            "official_url": f"{BASE}/screen/webReport/alertDetail/{en['id']}?lang=en",
            "image_url": f"{BASE}/public/api/notification/image/{photos[0]['id']}" if photos else None,
            "original_language": "en",
            "raw_data": raw, "content_hash": content_hash(raw),
        }
