from urllib.parse import parse_qs, urlparse

import requests

from .. import config
from .base import Connector, Unavailable


def page_ref(url):
    """Identifiant ou nom de la Page, extrait de son URL."""
    parsed = urlparse(url or "")
    if "id" in parse_qs(parsed.query):
        return parse_qs(parsed.query)["id"][0]
    return parsed.path.strip("/").split("/")[-1]


class PagesConnector(Connector):
    def fetch(self, source):
        if not config.META_TOKEN:
            raise Unavailable("META_ACCESS_TOKEN absent")
        ref = page_ref(source.get("url"))
        if not ref:
            raise ValueError("URL de la Page manquante")
        base = "https://graph.facebook.com/" + (f"{config.META_VERSION}/" if config.META_VERSION else "")
        url = f"{base}{ref}/posts"
        params = {"fields": "id,message,created_time,permalink_url,full_picture", "limit": 50}
        headers = {"Authorization": f"Bearer {config.META_TOKEN}"}
        for _ in range(config.MAX_PAGES):
            r = requests.get(url, params=params, headers=headers, timeout=config.TIMEOUT)
            data = r.json()
            if not r.ok:
                raise RuntimeError(f"Graph API {r.status_code} : {data.get('error', {}).get('message')}")
            for post in data.get("data", []):
                yield {"external_id": post["id"], "description": post.get("message"),
                       "published_at": post.get("created_time"), "url": post.get("permalink_url"),
                       "image_url": post.get("full_picture")}
            url, params = data.get("paging", {}).get("next"), None
            if not url:
                break
