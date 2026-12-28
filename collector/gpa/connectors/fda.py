
"""Connecteur FDA (États-Unis) — rapports d'application openFDA.
Alimentaire, médicaments et dispositifs médicaux.
API publique sans clé (OPENFDA_API_KEY facultative).
Interrogation par fenêtres mensuelles sur report_date.
Limites : 1000 résultats/requête, skip <= 25000 ; 404 = aucun résultat.
"""
from __future__ import annotations

import logging
import os
import re
import time
from datetime import date
from typing import Iterator
from urllib.parse import quote, urlencode

from .base import Connector, make_session, content_hash
from .cpsc import windows
from .util import parse_date, trunc
from ..classify import assess_risk

log = logging.getLogger("gpa.fda")

ENDPOINTS = {
    "food": "https://api.fda.gov/food/enforcement.json",
    "drug": "https://api.fda.gov/drug/enforcement.json",
    "device": "https://api.fda.gov/device/enforcement.json",
}


def _sector(kind: str, text: str) -> str:
    if kind == "device":
        return "medical_devices"

    if kind == "drug":
        return "other"

    return (
        "supplements"
        if re.search(r"dietary supplement|supplement", text, re.I)
        else "food"
    )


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
                    params = {
                        "search": (
                            f"report_date:"
                            f"[{w_start:%Y%m%d} TO {w_end:%Y%m%d}]"
                        ),
                        "limit": 1000,
                        "skip": skip,
                    }

                    if key:
                        params["api_key"] = key

                    r = self.session.get(
                        url,
                        params=params,
                        timeout=90,
                    )

                    if r.status_code == 404:
                        break

                    r.raise_for_status()
                    data = r.json()

                    results = data.get("results")

                    if not isinstance(results, list):
                        raise ValueError(
                            f"FDA/{kind} : réponse inattendue "
                            f"(clés : {sorted(data)[:10]})"
                        )

                    for rec in results:
                        count += 1
                        yield {
                            "kind": kind,
                            "rec": rec,
                        }

                    skip += len(results)

                    total = (
                        (data.get("meta") or {})
                        .get("results", {})
                        .get("total", 0)
                    )

                    if not results or skip >= total:
                        break

                    if self.delay:
                        time.sleep(self.delay)

                if self.delay:
                    time.sleep(self.delay)

            log.info(
                "FDA %s %s→%s : %d enregistrements",
                kind,
                since,
                until,
                count,
            )

    def normalize(self, raw: dict) -> dict:
        kind = raw["kind"]
        r = raw["rec"]

        # Identifiants FDA
        num = str(r.get("recall_number") or "").strip()
        event_id = str(r.get("event_id") or "").strip()

        # Empreinte stable
        record_hash = content_hash(raw)

        # Identifiant principal ou secondaire
        if num:
            source_record_id = f"{kind}:{num}"

        elif event_id:
            source_record_id = (
                f"{kind}:unclassified:{event_id}:{record_hash[:16]}"
            )

            log.warning(
                "FDA/%s : rappel sans recall_number, "
                "event_id=%s ; identifiant secondaire utilisé",
                kind,
                event_id,
            )

        else:
            source_record_id = (
                f"{kind}:unidentified:{record_hash}"
            )

            log.warning(
                "FDA/%s : rappel sans recall_number ni event_id ; "
                "identifiant basé sur le contenu utilisé",
                kind,
            )

        # Informations produit
        desc = str(r.get("product_description") or "").strip()
        reason = str(r.get("reason_for_recall") or "").strip() or None
        cls = str(r.get("classification") or "").strip()

        if not desc:
            desc = (
                f"Rappel FDA {num or event_id or record_hash[:12]}"
            )

        # Évaluation du risque
        level = {
            "class i": "high",
            "class ii": "medium",
            "class iii": "low",
        }.get(cls.lower())

        if level:
            risk = level
            basis = (
                f"Classification FDA « {cls} » "
                f"(gravité du danger pour la santé), "
                f"convertie en niveau GPA ({level}) "
                f"— classification indicative"
            )
        else:
            risk, basis = assess_risk(
                f"{reason or ''} {desc}"
            )

        # Date de publication
        d = parse_date(r.get("report_date"))

        # Marques
        brands = (
            (r.get("openfda") or {}).get("brand_name") or []
        )

        if isinstance(brands, str):
            brands = [brands]

        brand = brands[0] if brands else None

        # Détails du rappel
        detail = "; ".join(
            filter(
                None,
                [
                    r.get("voluntary_mandated"),
                    (
                        f"Statut : {r['status']}"
                        if r.get("status")
                        else None
                    ),
                    (
                        f"Quantité : {r['product_quantity']}"
                        if r.get("product_quantity")
                        else None
                    ),
                    (
                        f"Distribution : "
                        f"{trunc(r['distribution_pattern'], 200)}"
                        if r.get("distribution_pattern")
                        else None
                    ),
                ],
            )
        )

        # Liens officiels FDA
        if kind == "device":
            # Base officielle CDRH pour les dispositifs médicaux
            if num:
                official_url = (
                    "https://www.accessdata.fda.gov/scripts/"
                    "cdrh/cfdocs/cfRes/res.cfm?"
                    + urlencode({
                        "recallnumber": num,
                        "start_search": "1",
                    })
                )

            elif event_id:
                official_url = (
                    "https://www.accessdata.fda.gov/scripts/"
                    "cdrh/cfdocs/cfRes/res.cfm?"
                    + urlencode({
                        "event_id": event_id,
                        "start_search": "1",
                    })
                )

            else:
                official_url = (
                    "https://www.accessdata.fda.gov/scripts/"
                    "cdrh/cfdocs/cfRes/res.cfm"
                )

        else:
            # Recherche individuelle dans openFDA
            if num:
                query = f'recall_number:"{num}"'
                official_url = (
                    ENDPOINTS[kind]
                    + "?search="
                    + quote(query, safe=":")
                )

            elif event_id:
                query = f'event_id:"{event_id}"'
                official_url = (
                    ENDPOINTS[kind]
                    + "?search="
                    + quote(query, safe=":")
                )

            else:
                official_url = ENDPOINTS[kind]

        # Enregistrement normalisé
        return {
            "source_record_id": source_record_id,
            "title_original": trunc(desc, 200),
            "product_name": trunc(desc, 300),
            "brand": brand,
            "manufacturer": r.get("recalling_firm"),
            "model": None,
            "country_origin": r.get("country"),
            "country_published": "US",
            "publication_date": d.isoformat() if d else None,
            "sector": _sector(kind, desc),
            "risk_level": risk,
            "risk_level_basis": basis,
            "hazard_original": reason,
            "description_original": None,
            "measure_type": "recall",
            "measure_detail": detail or None,
            "official_url": official_url,
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": record_hash,
        }
