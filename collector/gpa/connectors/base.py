"""Interface commune des connecteurs. Un connecteur = un organisme, totalement indépendant des autres."""
from __future__ import annotations
import hashlib, json, logging
from abc import ABC, abstractmethod
from datetime import date
from typing import Iterator

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("gpa")

# Une réponse qui n'est pas du JSON (page d'erreur, blocage, maintenance…) donnait « Expecting value » sans dire d'où elle venait.
_original_json = requests.models.Response.json


def _json_with_context(self, **kwargs):
    try:
        return _original_json(self, **kwargs)
    except ValueError as e:
        raise ValueError(f"Réponse non JSON de {self.url} (HTTP {self.status_code}, {self.headers.get('content-type')}) : "
                         f"{self.text[:200]!r}") from e


requests.models.Response.json = _json_with_context


def make_session() -> requests.Session:
    """Session HTTP avec tentatives de reconnexion (erreurs réseau, 429, 5xx)."""
    s = requests.Session()
    retry = Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",), respect_retry_after_header=True)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = "GlobalProductAlerts/0.1 (veille publique; contact: voir site)"
    return s


def content_hash(raw: dict) -> str:
    return hashlib.sha256(json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Connector(ABC):
    source_id: str

    @abstractmethod
    def fetch(self, since: date, until: date) -> Iterator[dict]:
        """Renvoie les enregistrements bruts publiés/modifiés entre since et until (inclus)."""

    @abstractmethod
    def normalize(self, raw: dict) -> dict:
        """Transforme un enregistrement brut en dict aux colonnes de la table alerts.
        Une donnée absente reste None (jamais inventée) ; l'interface affiche « Non précisé »."""
