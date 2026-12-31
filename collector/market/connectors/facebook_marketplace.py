from .base import Connector, Unavailable


class MarketplaceConnector(Connector):
    def fetch(self, source):
        # Volontairement non implémenté : pas de collecte sans accès autorisé
        raise Unavailable("pas d'accès automatisé à Marketplace ; utilisez --import")
