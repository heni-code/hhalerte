"""Connecteur CPSC (États-Unis) — API REST publique, sans clé.
Doc : https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information
L'API renvoie un tableau JSON unique, sans pagination : on interroge par fenêtres de dates."""
from __future__ import annotations
import logging
from datetime import date, timedelta
from typing import Iterator

from .base import Connector, make_session, content_hash
from ..classify import classify_sector, assess_risk

log = logging.getLogger("gpa.cpsc")
BASE_URL = "https://www.saferproducts.gov/RestWebServices/Recall"
WINDOW_DAYS = 31


def windows(since: date, until: date, days: int = WINDOW_DAYS) -> Iterator[tuple[date, date]]:
    start = since
    while start <= until:
        end = min(start + timedelta(days=days - 1), until)
        yield start, end
        start = end + timedelta(days=1)


def _names(items, key="Name") -> list[str]:
    return [str(i[key]).strip() for i in (items or []) if isinstance(i, dict) and i.get(key)]


def _join(values: list[str]) -> str | None:
    values = list(dict.fromkeys(v for v in values if v))   # dédoublonne en gardant l'ordre
    return "; ".join(values) if values else None


class CPSCConnector(Connector):
    source_id = "cpsc"

    def __init__(self, session=None):
        self.session = session or make_session()

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        seen: set[str] = set()
        for w_start, w_end in windows(since, until):
            params = {"format": "json", "RecallDateStart": w_start.isoformat(),
                      "RecallDateEnd": w_end.isoformat()}
            r = self.session.get(BASE_URL, params=params, timeout=60)
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, list):
                raise ValueError(f"CPSC : réponse inattendue (type {type(data).__name__}) pour {params}")
            log.info("CPSC %s→%s : %d rappels", w_start, w_end, len(data))
            for rec in data:
                rid = str(rec.get("RecallID", ""))
                if rid and rid not in seen:
                    seen.add(rid)
                    yield rec

    def normalize(self, raw: dict) -> dict:
        products = raw.get("Products") or []
        product_names = _names(products)
        models = [p.get("Model") for p in products if isinstance(p, dict) and p.get("Model")]
        hazard = _join(_names(raw.get("Hazards")))
        remedies = _names(raw.get("Remedies")) + _names(raw.get("RemedyOptions"), "Option")
        title = (raw.get("Title") or "").strip() or None
        description = (raw.get("Description") or "").strip() or None
        images = raw.get("Images") or []
        image = next((i.get("URL") for i in images if isinstance(i, dict) and i.get("URL")), None)
        countries = _names(raw.get("ManufacturerCountries"), "Country")
        pub = (raw.get("LastPublishDate") or raw.get("LastPublishedDate") or "")[:10] or None
        product_name = _join(product_names)

        sector = classify_sector(" ".join(filter(None, [title, product_name, description])))
        risk, basis = assess_risk(" ".join(filter(None, [hazard, title, description])))

        return {
            "source_record_id": str(raw["RecallID"]),
            "title_original": title,
            "product_name": product_name,
            "brand": None,                       # l'API CPSC n'expose pas de champ « marque »
            "manufacturer": _join(_names(raw.get("Manufacturers"))),
            "model": _join(models),
            "country_origin": _join(countries),
            "country_published": "US",
            "publication_date": pub,
            "sector": sector,
            "risk_level": risk,
            "risk_level_basis": basis,
            "hazard_original": hazard,
            "description_original": description,
            "measure_type": "recall",
            "measure_detail": _join(remedies),
            "official_url": raw.get("URL"),
            "image_url": image,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
