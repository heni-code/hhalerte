from abc import ABC, abstractmethod


class Unavailable(Exception):
    """Aucun accès autorisé n'est disponible pour cette source."""


class Connector(ABC):
    @abstractmethod
    def fetch(self, source):
        """Retourne des dictionnaires : external_id, title, description, price,
        currency, governorate, published_at, url, image_url."""
