from .facebook_groups import GroupsConnector
from .facebook_marketplace import MarketplaceConnector
from .facebook_pages import PagesConnector

# Clé = marketplace_sources.source_type
CONNECTORS = {
    "page_post": PagesConnector,
    "group_post": GroupsConnector,
    "marketplace_listing": MarketplaceConnector,
}
