    
"""Connecteur OPSS (Royaume-Uni) — API publiques GOV.UK.

Source : GOV.UK Search API et Content API.
Sans clé API.
Licence : Open Government Licence v3.0.
Organisme : Office for Product Safety and Standards (OPSS).

Règles GPA :
- Utilisation de la véritable API JSON.
- Pagination des résultats.
- Récupération de first_published_at via Content API.
- Ne jamais utiliser public_timestamp comme date initiale.
- Date indisponible = None (NULL en base).
- Conservation des données originales.
"""

from __future__ import annotations
from bs4 import BeautifulSoup
import logging
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import parse_date, redact, trunc
from ..classify import assess_risk, classify_sector


log = logging.getLogger("gpa.opss")


# Véritable endpoint JSON de recherche GOV.UK
SEARCH_URL = "https://www.gov.uk/api/search.json"

# API officielle de consultation des fiches individuelles
CONTENT_URL = "https://www.gov.uk/api/content"

PAGE = 100


class OPSSConnector(Connector):

    source_id = "opss"

    def __init__(self, session=None):

        self.session = session or make_session()

        # Cache des métadonnées des fiches individuelles
        self._content_cache: dict[str, dict] = {}

    # --------------------------------------------------
    # RECUPERATION DES METADONNEES D'UNE ALERTE
    # --------------------------------------------------

    def _content_metadata(self, link: str) -> dict:
        """
        Consulte le Content API pour récupérer
        la date initiale de publication.

        Le champ first_published_at est utilisé.
        public_timestamp n'est jamais utilisé comme
        date initiale de publication.
        """

        if not link:
            return {}

        if link in self._content_cache:
            return self._content_cache[link]

        if not link.startswith("/") or link.startswith("//"):
            log.warning(
                "OPSS : chemin GOV.UK invalide : %s",
                link,
            )
            return {}

        url = CONTENT_URL + link

        try:

            response = self.session.get(
                url,
                timeout=60,
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise ValueError(
                    "Réponse Content API inattendue"
                )

            metadata = {
                "first_published_at": data.get(
                    "first_published_at"
                ),
                "public_updated_at": data.get(
                    "public_updated_at"
                ),
            }

            self._content_cache[link] = metadata

            return metadata

        except Exception as error:

            log.warning(
                "OPSS : impossible de récupérer "
                "les métadonnées de %s : %s",
                link,
                error,
            )

            # Ne jamais remplacer une date absente
            # par public_timestamp ou une autre date.
            self._content_cache[link] = {}

            return {}

  
    # --------------------------------------------------
    # EXTRACTION DU DANGER (HAZARD)
    # --------------------------------------------------
    def _extract_hazard(self, url: str) -> str | None:
        try:
            r = self.session.get(
                url,
                timeout=60,
            )
            r.raise_for_status()

            soup = BeautifulSoup(r.text, "html.parser")

            for heading in soup.find_all(["h2", "h3"]):
                if heading.get_text(" ", strip=True).lower() == "hazard":
                    content = []

                    for element in heading.find_all_next():
                        if element.name in ["h2", "h3"]:
                            break

                        if element.name in ["p", "li"]:
                            text = element.get_text(" ", strip=True)
                            if text:
                                content.append(text)

                    return " ".join(content) or None

        except Exception as exc:
            log.warning(
                "OPSS : impossible de récupérer Hazard pour %s : %s",
                url,
                exc,
            )

        return None

    # --------------------------------------------------
    # COLLECTE DES ALERTES
    # --------------------------------------------------
    def fetch(
        self,
        since: date,
        until: date,
    ) -> Iterator[dict]:
    def fetch(
        self,
        since: date,
        until: date,
    ) -> Iterator[dict]:

        start = 0

        seen: set[str] = set()

        while True:

            params = {
                "filter_content_store_document_type":
                    "product_safety_alert_report_recall",

                "order": "-public_timestamp",

                "count": PAGE,

                "start": start,

                "fields":
                    "title,link,description,public_timestamp",
            }

            response = self.session.get(
                SEARCH_URL,
                params=params,
                timeout=60,
            )

            response.raise_for_status()

            # Vérification du format de réponse
            content_type = response.headers.get(
                "content-type",
                "",
            ).lower()

            if "json" not in content_type:
                raise ValueError(
                    "OPSS : réponse non JSON "
                    f"(HTTP {response.status_code}, "
                    f"{content_type})"
                )

            data = response.json()

            if not isinstance(data, dict):
                raise ValueError(
                    "OPSS : réponse JSON invalide"
                )

            results = data.get("results")

            if not isinstance(results, list):
                raise ValueError(
                    "OPSS : champ results absent "
                    "ou format inattendu. "
                    f"Clés trouvées : {sorted(data.keys())}"
                )

            if not results:
                return

            for rec in results:

                if not isinstance(rec, dict):
                    continue

                link = rec.get("link")

                if not link:
                    log.warning(
                        "OPSS : résultat sans lien officiel"
                    )
                    continue

                if link in seen:
                    continue

                seen.add(link)

                # Récupération de la véritable date
                # initiale depuis le Content API.
                metadata = self._content_metadata(link)

                first_published = metadata.get(
                    "first_published_at"
                )

                publication_date = parse_date(
                    first_published
                ) if first_published else None

                # La date public_timestamp sert
                # uniquement à l'ordre de recherche.
                # Elle n'est pas utilisée pour filtrer
                # les dates initiales de publication.

                if publication_date is None:

                    log.warning(
                        "OPSS : date initiale indisponible "
                        "pour %s — publication_date = NULL",
                        link,
                    )

                elif publication_date < since:
                    continue

                elif publication_date > until:
                    continue

                # Conservation des données originales
                raw = dict(rec)

                raw["_first_published_at"] = (
                    first_published
                )

                raw["_public_updated_at"] = (
                    metadata.get("public_updated_at")
                )
                rec["hazard"] = self.get_hazard(rec["link"])
                yield raw

            # Pagination
            if len(results) < PAGE:
                return

            start += PAGE

    # --------------------------------------------------
    # NORMALISATION GPA
    # --------------------------------------------------

    def normalize(self, raw: dict) -> dict:

        title = (
            raw.get("title") or ""
        ).strip() or None

        desc = redact(
            (raw.get("description") or "").strip()
            or None
        )

        product = (
            (title or "").split(":", 1)[-1].strip()
            or None
        )

        text = " ".join(
            filter(None, [title, desc])
        )

        risk, basis = assess_risk(text)

        # Date initiale uniquement
        first_published = raw.get(
            "_first_published_at"
        )

        publication_date = (
            parse_date(first_published)
            if first_published
            else None
        )

        # Construction du lien officiel
        link = raw.get("link") or ""

        official_url = (
            "https://www.gov.uk" + link
            if link.startswith("/")
            and not link.startswith("//")
            else None
        )

        return {

            "source_record_id": link,

            "title_original": trunc(
                title,
                300,
            ),

            "product_name": trunc(
                product,
                300,
            ),

            "brand": None,

            "manufacturer": None,

            "model": None,

            "country_origin": None,

            "country_published": "GB",

            # Date initiale de publication.
            # Si absente : None = NULL en base.

            "publication_date": (
                publication_date.isoformat()
                if publication_date
                else None
            ),

            "sector": classify_sector(text),

            "risk_level": risk,

            "risk_level_basis": basis,

            "hazard_original": trunc(
                redact((raw.get("hazard") or "").strip() or None), 2000
             ),

            "description_original": desc,

            "measure_type": (
                "recall"
                if (title or "").lower().startswith(
                    "product recall"
                )
                else "warning"
            ),

            "measure_detail": None,

            "official_url": official_url,

            "image_url": None,

            "original_language": "en",

            # Données originales et métadonnées
            "raw_data": raw,

            "content_hash": content_hash(raw),
        }
