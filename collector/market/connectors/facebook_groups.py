from .base import Connector, Unavailable


class GroupsConnector(Connector):
    def fetch(self, source):
        # Volontairement non implémenté : pas de collecte sans accès autorisé
        raise Unavailable("pas d'accès automatisé aux groupes ; utilisez --import")
