"""Connecteur RappelConso (France) — données ouvertes, Licence Ouverte 2.0, sans clé.
Jeu de données : https://data.economie.gouv.fr/explore/dataset/rappelconso-v2-gtin-espaces/
Les textes sont déjà en français : aucune traduction."""
from __future__ import annotations
import logging, re
from datetime import date, timedelta
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import parse_date, redact, strip_html, trunc
from ..classify import classify_sector

log = logging.getLogger("gpa.rappelconso")
URL = ("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/"
       "rappelconso-v2-gtin-espaces/exports/json")

# Les règles communes sont surtout en anglais : termes français propres à cette source.
HIGH = re.compile(r"incendie|explosion|[ée]lectrocution|[ée]touffement|[ée]tranglement|strangulation|suffocation|"
                  r"asphyxie|noyade|monoxyde|list[ée]ri|salmonel|escherichia|e\. ?coli|botuli|d[ée]c[èe]s|mortel", re.I)
MEDIUM = re.compile(r"br[ûu]lure|coupure|chute|bless|l[ée]sion|allerg|corps [ée]tranger|chimique|d[ée]passement|"
                    r"intoxication|choc [ée]lectrique|contamin", re.I)


def _get(raw: dict, *names: str) -> str | None:
    for n in names:
        v = raw.get(n)
        if isinstance(v, list):
            v = " ; ".join(str(x) for x in v if x)
        if v not in (None, ""):
            return str(v).strip() or None
    return None


def _risk(text: str) -> tuple[str, str]:
    for level, rx, fr in (("high", HIGH, "élevé"), ("medium", MEDIUM, "moyen")):
        m = rx.search(text)
        if m:
            return level, f"Règle GPA v1 (français) : terme « {m.group(0).lower()} » détecté → {fr}"
    return "low", "Règle GPA v1 (français) : aucun terme de danger grave identifié → faible"


class RappelConsoConnector(Connector):
    source_id = "rappelconso"

    def __init__(self, session=None):
        self.session = session or make_session()

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        where = (f"date_publication >= date'{since.isoformat()}' AND "
                 f"date_publication < date'{(until + timedelta(days=1)).isoformat()}'")
        r = self.session.get(URL, params={"where": where}, timeout=180)
        r.raise_for_status()
        data = r.json()
        if not isinstance(data, list):
            raise ValueError("RappelConso : réponse inattendue (une liste était attendue)")
        if data and not (_get(data[0], "id", "numero_fiche", "reference_fiche")
                         and _get(data[0], "date_publication", "date_de_publication")):
            raise ValueError(f"RappelConso : champs non reconnus. Clés trouvées : {sorted(data[0])}")
        log.info("RappelConso %s→%s : %d fiches", since, until, len(data))
        seen: set[str] = set()
        for rec in data:
            rid = _get(rec, "id", "numero_fiche", "reference_fiche")
            category = _get(rec, "categorie_produit", "categorie_de_produit") or ""
            if "aliment" in category.lower():          # l'alimentaire est exclu
                continue
            if rid and rid not in seen:
                seen.add(rid)
                yield rec

    def normalize(self, raw: dict) -> dict:
        brand = _get(raw, "marque_produit", "nom_de_la_marque_du_produit")
        models = _get(raw, "modeles_ou_references", "noms_des_modeles_ou_references")
        product = _get(raw, "libelle", "sous_categorie_produit", "sous_categorie_de_produit") or models
        category = _get(raw, "categorie_produit", "categorie_de_produit") or ""
        sub = _get(raw, "sous_categorie_produit", "sous_categorie_de_produit") or ""
        reason = redact(strip_html(_get(raw, "motif_rappel", "motif_du_rappel")))
        risks = redact(strip_html(_get(raw, "risques_encourus", "risques_encourus_par_le_consommateur")))
        hazard = " — ".join(x for x in (risks, reason) if x) or None
        title = " : ".join(x for x in (" ".join(filter(None, [brand, product])), reason) if x) or None
        sector = "food" if "aliment" in category.lower() else classify_sector(f"{category} {sub} {product or ''}")
        risk, basis = _risk(hazard or "")
        image = re.search(r"https?://[^\s|;,]+", _get(raw, "liens_vers_les_images", "liens_vers_images") or "")
        d = parse_date(_get(raw, "date_publication", "date_de_publication"))
        title, product = trunc(title, 300), trunc(product, 300)
        return {
            "source_record_id": _get(raw, "id", "numero_fiche", "reference_fiche"),
            "title_original": title, "title_fr": title,
            "product_name": product, "brand": brand, "manufacturer": None,
            "model": trunc(models, 300), "country_origin": None, "country_published": "FR",
            "publication_date": d.isoformat() if d else None,
            "sector": sector, "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": hazard, "hazard_fr": hazard,
            "description_original": None, "description_fr": None,
            "measure_type": "recall",
            "measure_detail": trunc(redact(strip_html(_get(
                raw, "conduites_a_tenir_par_le_consommateur"))), 600),
            "official_url": _get(raw, "lien_vers_la_fiche_rappel"),
            "image_url": image.group(0) if image else None,
            "original_language": "fr",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
