"""Connecteur OPSS (Royaume-Uni) — API de recherche publique de GOV.UK, sans clé.
Licence : Open Government Licence v3.0 (citer l'Office for Product Safety and Standards)."""
from __future__ import annotations
import logging
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import parse_date, redact, trunc
from ..classify import assess_risk, classify_sector

log = logging.getLogger("gpa.opss")
URL = "https://www.gov.uk/product-safety-alerts-reports-recalls"
PAGE = 100


class OPSSConnector(Connector):
    source_id = "opss"

    def __init__(self, session=None):
        self.session = session or make_session()

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        start = 0
        while True:
            r = self.session.get(URL, params={
                "filter_content_store_document_type": "product_safety_alert_report_recall",
                "order": "-public_timestamp", "count": PAGE, "start": start,
                "fields": "title,link,description,public_timestamp"}, timeout=60)
            r.raise_for_status()
            results = r.json().get("results")
            if results is None:
                raise ValueError("OPSS : réponse inattendue (champ « results » absent)")
            for rec in results:
                d = parse_date(rec.get("public_timestamp"))
                if d is None or not rec.get("link"):
                    raise ValueError(f"OPSS : champs non reconnus. Clés trouvées : {sorted(rec)}")
                if d < since:          # résultats du plus récent au plus ancien
                    return
                if d <= until:
                    yield rec
            if len(results) < PAGE:
                return
            start += PAGE

    def normalize(self, raw: dict) -> dict:
        title = (raw.get("title") or "").strip() or None
        desc = redact((raw.get("description") or "").strip() or None)
        product = (title or "").split(":", 1)[-1].strip() or None
        text = " ".join(filter(None, [title, desc]))
        risk, basis = assess_risk(text)
        return {
            "source_record_id": raw["link"],
            "title_original": trunc(title, 300),
            "product_name": trunc(product, 300),
            "brand": None, "manufacturer": None, "model": None, "country_origin": None,
            "country_published": "GB",
            "publication_date": parse_date(raw["public_timestamp"]).isoformat(),  # dernière mise à jour
            "sector": classify_sector(text),
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": None,
            "description_original": desc,
            "measure_type": "recall" if (title or "").lower().startswith("product recall") else "warning",
            "measure_detail": None,
            "official_url": "https://www.gov.uk" + raw["link"],
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
