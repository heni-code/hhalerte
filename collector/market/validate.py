from urllib.parse import urlparse

from . import config


def errors(item):
    found = []
    if len(item["product_title"]) < 3:
        found.append("titre inexploitable")
    url = urlparse(item["original_url"])
    if url.scheme != "https" or not url.netloc:
        found.append("URL invalide")
    if item["price"] is not None and not 0 <= item["price"] < 100000:
        found.append("prix incohérent")
    if not item["category_id"] or item["confidence"] < config.MIN_CONFIDENCE:
        found.append("hors catégorie active")
    return found
