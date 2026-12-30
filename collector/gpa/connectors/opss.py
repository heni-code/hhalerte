"""Connecteur OPSS (Royaume-Uni) — API publiques GOV.UK (Search API et Content API), sans clé.
Licence : Open Government Licence v3.0. Organisme : Office for Product Safety and Standards.
La date de publication est first_published_at ; public_timestamp n'est jamais utilisé comme date initiale.
Date indisponible = None (NULL en base)."""
from __future__ import annotations
import html
import json
import logging
import re
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import parse_date, redact, strip_html, trunc
from ..classify import assess_risk, classify_sector
from ..images import image_from_pdf

log = logging.getLogger("gpa.opss")
SEARCH_URL = "https://www.gov.uk/api/search.json"
CONTENT_URL = "https://www.gov.uk/api/content"
PAGE = 100
PDF = re.compile(r"https://assets\.publishing\.service\.gov\.uk/media/[\w-]+/[^\"\\<> ]+?\.pdf", re.I)
# Titre « Hazard » puis tout le texte jusqu'au titre suivant.
HAZARD = re.compile(r"<h([23])\b[^>]*>\s*Hazards?\s*</h\1>(.*?)(?=<h[23]\b|\Z)", re.S | re.I)


def extract_hazard(body: str | None) -> str | None:
    m = HAZARD.search(body or "")
    if not m:
        return None
    return " ".join(html.unescape(strip_html(m.group(2)) or "").split()) or None


class OPSSConnector(Connector):
    source_id = "opss"

    def __init__(self, session=None):
        self.session = session or make_session()

    def _content(self, link: str) -> dict:
        """Fiche individuelle : date initiale et texte (dont le danger), en une seule requête."""
        if not link.startswith("/") or link.startswith("//"):
            log.warning("OPSS : chemin GOV.UK invalide : %s", link)
            return {}
        try:
            r = self.session.get(CONTENT_URL + link, timeout=60)
            r.raise_for_status()
            data = r.json()
            return data if isinstance(data, dict) else {}
        except Exception as error:  # noqa: BLE001
            log.warning("OPSS : fiche illisible %s : %s", link, error)
            return {}

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        start = 0
        seen: set[str] = set()
        while True:
            r = self.session.get(SEARCH_URL, params={
                "filter_content_store_document_type": "product_safety_alert_report_recall",
                "order": "-public_timestamp", "count": PAGE, "start": start,
                "fields": "title,link,description,public_timestamp"}, timeout=60)
            r.raise_for_status()
            data = r.json()
            results = data.get("results") if isinstance(data, dict) else None
            if not isinstance(results, list):
                raise ValueError("OPSS : champ results absent ou format inattendu")
            for rec in results:
                link = rec.get("link")
                if not link or link in seen:
                    continue
                seen.add(link)
                # Sert seulement à arrêter la recherche : une fiche modifiée avant « since »
                # ne peut pas avoir été publiée après.
                updated = parse_date(rec.get("public_timestamp"))
                if updated and updated < since:
                    return
                fiche = self._content(link)
                first = fiche.get("first_published_at")
                published = parse_date(first) if first else None
                if published is None:
                    log.warning("OPSS : date initiale indisponible pour %s", link)
                elif not since <= published <= until:
                    continue
                details = fiche.get("details") or {}
                body = details.get("body")
                if isinstance(body, list):          # certaines fiches donnent plusieurs formats
                    body = next((b.get("content") for b in body if b.get("content_type") == "text/html"), None)
                pdf = PDF.search(json.dumps(fiche))
                image = image_from_pdf(self.session, pdf.group(0), "opss-" + link.rstrip("/").rsplit("/", 1)[-1][:120]) if pdf else None
                yield {**rec, "image_url": image, "_first_published_at": first,
                       "_public_updated_at": fiche.get("public_updated_at"),
                       "hazard": extract_hazard(body)}
            if len(results) < PAGE:
                return
            start += PAGE

    def normalize(self, raw: dict) -> dict:
        title = (raw.get("title") or "").strip() or None
        desc = redact((raw.get("description") or "").strip() or None)
        hazard = trunc(redact(raw.get("hazard")), 2000)
        product = (title or "").split(":", 1)[-1].strip() or None
        text = " ".join(filter(None, [title, desc, hazard]))
        risk, basis = assess_risk(text)
        first = raw.get("_first_published_at")
        published = parse_date(first) if first else None
        link = raw.get("link") or ""
        return {
            "source_record_id": link,
            "title_original": trunc(title, 300),
            "product_name": trunc(product, 300),
            "brand": None, "manufacturer": None, "model": None,
            "country_origin": None, "country_published": "GB",
            "publication_date": published.isoformat() if published else None,
            "sector": classify_sector(text),
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": hazard,
            "description_original": desc,
            "measure_type": "recall" if (title or "").lower().startswith("product recall") else "warning",
            "measure_detail": None,
            "official_url": "https://www.gov.uk" + link if link.startswith("/") and not link.startswith("//") else None,
            "image_url": raw.get("image_url"),
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
