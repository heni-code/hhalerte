"""Connecteur Product Safety Australia (ACCC) — flux RSS des rappels, par catégorie de produits.
Pas d'API officielle : on lit le flux général et les flux des catégories principales (le secteur GPA se déduit du flux).
Le flux ne donne qu'un résumé : le texte complet est sur la page officielle (lien conservé).
Limite : un flux RSS ne remonte pas toujours loin dans le temps ; on tente la pagination (?page=N) et on s'arrête dès
qu'elle ne renvoie plus de nouveauté."""
from __future__ import annotations
import logging, time
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import strip_html, trunc
from ..classify import assess_risk, classify_sector

log = logging.getLogger("gpa.product_safety_au")
FEED = "https://www.productsafety.gov.au/rss/recalls.xml"
MAX_PAGES = 20
CATEGORIES = {  # identifiant de catégorie ACCC -> secteur GPA (None = classement par mots-clés)
    "10001": "toys_childcare", "10017": "chemicals", "10024": "textiles", "10030": "cosmetics",
    "10035": "electrical_electronics", "10042": "food", "10043": "appliances", "10044": "furniture_household",
    "10060": "machinery", "10067": "toys_childcare", "10087": "sports_leisure", "10104": "vehicles",
    "10110": "vehicles", "10118": None, "40159": None,
}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_items(content: bytes) -> list[dict]:
    head = content[:4000].lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise ValueError("RSS refusé (déclaration DOCTYPE/ENTITY inattendue)")
    root = ET.fromstring(content)
    items = []
    for it in root.iter():
        if _local(it.tag) != "item":
            continue
        f = {_local(c.tag).lower(): (c.text or "").strip() for c in it}
        if f.get("link"):
            items.append(f)
    return items


class ProductSafetyAUConnector(Connector):
    source_id = "product_safety_au"

    def __init__(self, session=None, delay: float = 1.0):
        self.session = session or make_session()
        self.delay = delay

    def _pages(self, category: str | None) -> Iterator[dict]:
        seen: set[str] = set()
        for page in range(MAX_PAGES):
            params = {}
            if category:
                params["f[]"] = f"field_psa_product_category:{category}"
            if page:
                params["page"] = page
            r = self.session.get(FEED, params=params, timeout=60)
            r.raise_for_status()
            items = parse_items(r.content)
            fresh = [i for i in items if i["link"] not in seen]
            if not fresh:
                return
            seen.update(i["link"] for i in fresh)
            yield from fresh
            if self.delay:
                time.sleep(self.delay)

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        found: dict[str, dict] = {}
        feeds = [c for c in CATEGORIES] + [None]       # catégories d'abord : le secteur le plus précis l'emporte
        for cat in feeds:
            n = 0
            for it in self._pages(cat):
                try:
                    d = parsedate_to_datetime(it.get("pubdate", "")).date()
                except (TypeError, ValueError):
                    continue
                if not (since <= d <= until):
                    continue
                n += 1
                rec = found.setdefault(it["link"], {"item": it, "date": d.isoformat(), "category": None})
                if cat and CATEGORIES.get(cat) and not rec["category"]:
                    rec["category"] = cat
            log.info("ACCC flux %s : %d rappels dans la période", cat or "général", n)
        if not found:
            log.warning("ACCC : aucun rappel trouvé dans la période (flux vide ou format inattendu)")
        yield from found.values()

    def normalize(self, raw: dict) -> dict:
        it = raw["item"]
        title = strip_html(it.get("title"))
        desc = strip_html(it.get("description"))
        text = " ".join(filter(None, [title, desc]))
        sector = CATEGORIES.get(raw["category"]) if raw["category"] else None
        risk, basis = assess_risk(text)
        return {
            "source_record_id": it.get("guid") or it["link"],
            "title_original": trunc(title, 250),
            "product_name": trunc(title, 300),
            "brand": None, "manufacturer": None, "model": None, "country_origin": None,
            "country_published": "AU",
            "publication_date": raw["date"],
            "sector": sector or classify_sector(text),
            "risk_level": risk,
            "risk_level_basis": basis + " (résumé du flux RSS uniquement : consulter l'avis officiel)",
            "hazard_original": None,
            "description_original": trunc(desc, 2000),
            "measure_type": "recall", "measure_detail": None,
            "official_url": it["link"],
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
