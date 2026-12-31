import requests

from . import config


def _call(method, table, prefer=None, **kwargs):
    headers = {"apikey": config.SUPABASE_KEY,
               "Authorization": f"Bearer {config.SUPABASE_KEY}"}
    if prefer:
        headers["Prefer"] = prefer
    r = requests.request(method, f"{config.SUPABASE_URL}/rest/v1/{table}",
                         headers=headers, timeout=config.TIMEOUT, **kwargs)
    if not r.ok:
        raise RuntimeError(f"Supabase {r.status_code} : {r.text[:300]}")
    return r.json() if r.content else []


def active_sources():
    return _call("GET", "marketplace_sources", params={"active": "eq.true", "select": "*"})


def get_source(source_id):
    rows = _call("GET", "marketplace_sources", params={"id": f"eq.{source_id}", "select": "*"})
    if not rows:
        raise SystemExit(f"Source inconnue : {source_id}")
    return rows[0]


def recent_listings(limit=1000):
    return _call("GET", "marketplace_listings", params={
        "select": "source_id,external_id,original_url,product_title,price",
        "order": "collected_at.desc", "limit": limit})


def insert_listings(rows):
    """Ignore les annonces déjà connues, pour ne pas écraser leur validation."""
    if not rows:
        return 0
    created = _call("POST", "marketplace_listings", json=rows,
                    params={"on_conflict": "source_id,external_id"},
                    prefer="resolution=ignore-duplicates,return=representation")
    return len(created)


def log(source_id, started_at, finished_at, status, count=0, error=None):
    _call("POST", "marketplace_collection_logs", json={
        "source_id": source_id, "started_at": started_at, "finished_at": finished_at,
        "status": status, "items_count": count, "error_message": error})
