"""Connecteur FDA (États-Unis) — rapports d'application (« enforcement reports ») openFDA : alimentaire, médicaments, dispositifs.
API publique sans clé (clé facultative : variable OPENFDA_API_KEY). Interrogation par fenêtres mensuelles sur report_date.
Limites de l'API : 1000 résultats par requête, skip <= 25000 ; code 404 = aucun résultat."""
from __future__ import annotations
import logging, os, re, time
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .cpsc import windows
from .util import parse_date, trunc
from ..classify import assess_risk

log = logging.getLogger("gpa.fda")
ENDPOINTS = {"food": "https://api.fda.gov/food/enforcement.json",
             "drug": "https://api.fda.gov/drug/enforcement.json",
             "device": "https://api.fda.gov/device/enforcement.json"}


def _sector(kind: str, text: str) -> str:
    if kind == "device":
        return "medical_devices"
    if kind == "drug":
        return "other"
    return "supplements" if re.search(r"dietary supplement|supplement", text, re.I) else "food"


class FDAConnector(Connector):
    source_id = "fda"

    def __init__(self, session=None, delay: float = 0.3):
        self.session = session or make_session()
        self.delay = delay

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        key = os.environ.get("OPENFDA_API_KEY")
        for kind, url in ENDPOINTS.items():
            count = 0
            for w_start, w_end in windows(since, until, 31):
                skip = 0
                while skip <= 25000:
                    params = {"search": f"report_date:[{w_start:%Y%m%d} TO {w_end:%Y%m%d}]", "limit": 1000, "skip": skip}
                    if key:
                        params["api_key"] = key
                    r = self.session.get(url, params=params, timeout=90)
                    if r.status_code == 404:          # openFDA répond 404 quand rien ne correspond
                        break
                    r.raise_for_status()
                    data = r.json()
                    results = data.get("results")
                    if not isinstance(results, list):
                        raise ValueError(f"FDA/{kind} : réponse inattendue (clés : {sorted(data)[:10]})")
                    for rec in results:
                        count += 1
                        yield {"kind": kind, "rec": rec}
                    skip += len(results)
                    total = (data.get("meta") or {}).get("results", {}).get("total", 0)
                    if not results or skip >= total:
                        break
                    if self.delay:
                        time.sleep(self.delay)
                if self.delay:
                    time.sleep(self.delay)
            log.info("FDA %s %s→%s : %d enregistrements", kind, since, until, count)

    def normalize(self, raw: dict) -> dict:
        kind, r = raw["kind"], raw["rec"]
        num = r.get("recall_number")
        if not num:
            raise ValueError("FDA : enregistrement sans recall_number")
        desc = (r.get("product_description") or "").strip()
        reason = (r.get("reason_for_recall") or "").strip() or None
        cls = (r.get("classification") or "").strip()
        level = {"class i": "high", "class ii": "medium", "class iii": "low"}.get(cls.lower())
        if level:
            risk, basis = level, f"Classification FDA « {cls} » (gravité du danger pour la santé), convertie en niveau GPA ({level}) — classification indicative"
        else:
            risk, basis = assess_risk(f"{reason or ''} {desc}")
        d = parse_date(r.get("report_date"))
        brands = (r.get("openfda") or {}).get("brand_name") or []
        detail = "; ".join(filter(None, [r.get("voluntary_mandated"), f"Statut : {r['status']}" if r.get("status") else None,
                                        f"Quantité : {r['product_quantity']}" if r.get("product_quantity") else None,
                                        f"Distribution : {trunc(r['distribution_pattern'], 200)}" if r.get("distribution_pattern") else None]))
        return {
            "source_record_id": f"{kind}:{num}",
            "title_original": trunc(desc, 200),
            "product_name": trunc(desc, 300),
            "brand": brands[0] if brands else None,
            "manufacturer": r.get("recalling_firm"),
            "model": None,
            "country_origin": r.get("country"),
            "country_published": "US",
            "publication_date": d.isoformat() if d else None,
            "sector": _sector(kind, desc),
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": reason, "description_original": None,
            "measure_type": "recall", "measure_detail": detail or None,
            # L'API ne fournit pas de page publique par rappel : le lien mène à l'enregistrement officiel (JSON).
            "official_url": f"{ENDPOINTS[kind]}?search=recall_number:%22{num}%22",
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
