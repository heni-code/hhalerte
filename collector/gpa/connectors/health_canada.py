"""Connecteur Santé Canada — « Rappels et avis de sécurité » (données ouvertes, licence du gouvernement ouvert – Canada).
Un seul fichier JSON (tous les avis, mis à jour quotidiennement). On lit la version anglaise et la version
française officielle (texte français sans traduction automatique), rapprochées par identifiant d'avis.
Les noms de champs sont lus de façon tolérante ; si le format n'est pas reconnu, l'erreur affiche les clés trouvées."""
from __future__ import annotations
import logging, re
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import akey, level_from_class, parse_date, redact, strip_html, trunc
from ..classify import assess_risk, classify_sector

log = logging.getLogger("gpa.health_canada")
URL_EN = "https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json"
URL_FR = "https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/SCRSAMDonneesOuvertes.json"
BASE = "https://recalls-rappels.canada.ca"
ALIASES = {
    "id": ("nid", "id", "recallid", "noavis", "numerodavis"),
    "title": ("title", "titre"),
    "organization": ("organization", "organisation"),
    "product": ("product", "produit"),
    "issue": ("issue", "probleme"),
    "category": ("category", "categorie"),
    "recall_class": ("recallclass", "classederappel", "classedurappel"),
    "updated": ("lastupdated", "dernieremiseajour", "datedemiseajour"),
    "archived": ("archived", "archive", "archivage"),
    "url": ("url",),
    "what": ("whattodo", "quoifaire", "mesuresaprendre"),
}


def _map(rec: dict) -> dict[str, str]:
    flat = {akey(k): v for k, v in rec.items()}
    out = {}
    for canon, names in ALIASES.items():
        for n in names:
            v = flat.get(n)
            if v not in (None, "", "--"):
                out[canon] = str(v).strip()
                break
    return out


def _records(data) -> list[dict]:
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [])
    return [r for r in data if isinstance(r, dict)]


def _truthy(v) -> bool:
    return str(v or "").strip().lower() in {"yes", "true", "1", "oui", "y"}


def _sector(m: dict) -> str:
    text = " ".join(m.get(k, "") for k in ("category", "organization")).lower()
    if "natural health" in text or "produits de sante naturels" in akey(text):
        return "supplements"
    if "medical device" in text or "instruments medicaux" in akey(text):
        return "medical_devices"
    if "cosmetic" in text:
        return "cosmetics"
    if re.search(r"\b(vehicle|car|truck|motorcycle|tire|tires|transport canada|vehicule|voiture)\b", text):
        return "vehicles"
    if re.search(r"\b(food|cfia|canadian food inspection|aliment)", text):
        return "food"
    if re.search(r"\b(drug|biologic|veterinary|medicament)", text):
        return "other"
    return classify_sector(" ".join(filter(None, [m.get("category"), m.get("product"), m.get("title")])))


class HealthCanadaConnector(Connector):
    source_id = "health_canada"

    def __init__(self, session=None):
        self.session = session or make_session()

    def _load(self, url: str) -> list[dict]:
        r = self.session.get(url, timeout=180)
        r.raise_for_status()
        return _records(r.json())

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        en = self._load(URL_EN)
        if not en:
            raise ValueError("Santé Canada : fichier JSON vide ou de structure inattendue")
        sample = _map(en[0])
        if "id" not in sample or "title" not in sample:
            raise ValueError(f"Santé Canada : champs non reconnus. Clés trouvées : {sorted(en[0].keys())[:30]}")
        try:
            fr = {_map(r).get("id"): r for r in self._load(URL_FR)}
        except Exception as e:  # noqa: BLE001 — le français officiel est un plus
            log.warning("Fichier français indisponible, traduction automatique en secours : %s", e)
            fr = {}
        bad = 0
        for rec in en:
            m = _map(rec)
            d = parse_date(m.get("updated"))
            if d is None:
                bad += 1
                continue
            if _truthy(m.get("archived")) or not (since <= d <= until) or not m.get("id"):
                continue
            yield {"id": m["id"], "en": rec, "fr": fr.get(m["id"])}
        if bad > len(en) / 2:
            raise ValueError(f"Santé Canada : dates illisibles pour {bad}/{len(en)} avis (clés : {sorted(en[0].keys())[:30]})")

    def normalize(self, raw: dict) -> dict:
        en = _map(raw["en"])
        fr = _map(raw["fr"]) if raw.get("fr") else {}
        url = en.get("url") or ""
        if url and not url.startswith("http"):
            url = BASE + (url if url.startswith("/") else "/" + url)
        title = en.get("title", "")
        text = " ".join(filter(None, [en.get("issue"), title, en.get("product")]))
        level = level_from_class(en.get("recall_class"))
        if level:
            risk, basis = level, f"Classe « {en['recall_class']} » indiquée par la source, convertie en niveau GPA ({level}) — classification indicative"
        else:
            risk, basis = assess_risk(text)
        tl = title.lower()
        measure = "recall" if "recall" in tl else "warning" if re.search(r"alert|advisory|warning|safety", tl) else None
        what = redact(strip_html(fr.get("what") or en.get("what")))
        return {
            "source_record_id": raw["id"],
            "title_original": title or None,
            "title_fr": fr.get("title"),
            "product_name": trunc(en.get("product"), 300),
            "brand": None, "manufacturer": None, "model": None, "country_origin": None,
            "country_published": "CA",
            "publication_date": parse_date(en.get("updated")).isoformat(),   # date de dernière mise à jour de l'avis
            "sector": _sector(en),
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": en.get("issue"), "hazard_fr": fr.get("issue"),
            "description_original": None, "description_fr": None,
            "measure_type": measure,
            "measure_detail": trunc(what, 600),
            "official_url": url or None,
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
