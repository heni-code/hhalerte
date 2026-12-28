"""Connecteur OECD GlobalRecalls — flux RSS officiel des rappels ajoutés depuis 7 jours.
Pas d'historique : une collecte interrompue plus de 7 jours perd des alertes. © OECD (citer la source)."""
from __future__ import annotations
import logging, re
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import redact, strip_html, trunc
from ..classify import assess_risk, classify_sector

log = logging.getLogger("gpa.oecd")
URL = "https://globalrecalls.oecd.org/ws/rss.xqy"
# Pays déjà collectés directement chez l'autorité d'origine : ignorés pour éviter les doublons.
DEJA_COUVERTS = {"US", "CA", "AU", "GB", "EU"}
_CODE = re.compile(r"/Recall/([A-Z]{2})/([A-Z]{2})/", re.I)


def _day(s: str | None) -> date | None:
    try:
        return parsedate_to_datetime(s).date()
    except (TypeError, ValueError):
        return None


class OECDConnector(Connector):
    source_id = "oecd"

    def __init__(self, session=None):
        self.session = session or make_session()

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        r = self.session.get(URL, timeout=120)
        r.raise_for_status()
        items = ET.fromstring(r.content).findall(".//item")
        records = [{c.tag.split("}")[-1]: (c.text or "").strip() for c in item} for item in items]
        log.info("OECD : %d éléments dans le flux", len(records))
        readable = 0
        seen: set[str] = set()
        for rec in records:
            m = _CODE.search(f"{rec.get('guid', '')} {rec.get('link', '')}".replace("%2F", "/"))
            d = _day(rec.get("pubDate"))
            if not (m and d):
                continue
            readable += 1
            lang, country = m[1].upper(), m[2].upper()
            key = rec.get("guid") or rec.get("link")
            if lang != "EN" or country in DEJA_COUVERTS or key in seen or not (since <= d <= until):
                continue
            seen.add(key)
            yield {**rec, "_country": country}
        if records and not readable:
            raise ValueError(f"OECD : flux non reconnu. Champs trouvés : {sorted(records[0])} ; exemple : {records[0]}"[:900])

    def normalize(self, raw: dict) -> dict:
        title = strip_html(raw.get("title"))
        desc = redact(strip_html(raw.get("description")))
        title = title or trunc(desc, 120)
        text = " ".join(filter(None, [title, desc]))
        risk, basis = assess_risk(text)
        return {
            "source_record_id": raw.get("guid") or raw.get("link"),
            "title_original": trunc(title, 300),
            "product_name": trunc(title, 300),
            "brand": None, "manufacturer": None, "model": None, "country_origin": None,
            "country_published": raw["_country"],
            "publication_date": _day(raw["pubDate"]).isoformat(),  # date d'ajout au portail
            "sector": classify_sector(text),
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": None,
            "description_original": desc,
            "measure_type": "recall",
            "measure_detail": None,
            "official_url": raw.get("link") or None,
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
