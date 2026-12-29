"""Accès Supabase via l'API REST PostgREST (clé service_role, uniquement côté collecteur)."""
from __future__ import annotations
import requests


class Db:
    def __init__(self, url: str, service_key: str):
        self.base = url.rstrip("/") + "/rest/v1"
        self.s = requests.Session()
        self.s.headers.update({"apikey": service_key, "Authorization": f"Bearer {service_key}",
                               "Content-Type": "application/json"})

    def _req(self, method, path, **kw):
        r = self.s.request(method, f"{self.base}/{path}", timeout=60, **kw)
        if not r.ok:
            raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
        return r

    def source(self, source_id: str) -> dict | None:
        rows = self._req("GET", f"sources?id=eq.{source_id}&select=*").json()
        return rows[0] if rows else None

    def existing(self, source_id: str, record_ids: list[str]) -> dict[str, dict]:
        """source_record_id -> {id, content_hash, translation_status} pour les alertes déjà en base."""
        out: dict[str, dict] = {}
        for i in range(0, len(record_ids), 100):
            chunk = record_ids[i:i + 100]
            in_list = ",".join('"' + c.replace('"', "") + '"' for c in chunk)
            rows = self._req("GET", f"alerts?source_id=eq.{source_id}&source_record_id=in.({in_list})"
                                    "&select=id,source_record_id,content_hash,translation_status").json()
            out.update({r["source_record_id"]: r for r in rows})
        return out

    def upsert_alerts(self, rows: list[dict]) -> list[dict]:
        res: list[dict] = []
        for i in range(0, len(rows), 100):
            r = self._req("POST", "alerts?on_conflict=source_id,source_record_id", json=rows[i:i + 100],
                          headers={"Prefer": "resolution=merge-duplicates,return=representation"})
            res.extend(r.json())
        return res

    def upsert_alert_sources(self, rows: list[dict]) -> None:
        for i in range(0, len(rows), 100):
            self._req("POST", "alert_sources?on_conflict=alert_id,source_id", json=rows[i:i + 100],
                      headers={"Prefer": "resolution=merge-duplicates,return=minimal"})

    def log_start(self, source_id: str) -> str:
        r = self._req("POST", "collection_logs", json={"source_id": source_id},
                      headers={"Prefer": "return=representation"})
        return r.json()[0]["id"]

    def log_finish(self, log_id: str, **fields) -> None:
        self._req("PATCH", f"collection_logs?id=eq.{log_id}", json=fields)

    def touch_source(self, source_id: str, ts_iso: str) -> None:
        self._req("PATCH", f"sources?id=eq.{source_id}", json={"last_successful_collection": ts_iso})

    def pending_translations(self, limit: int = 1000) -> list[dict]:
        """Alertes à traduire : d'abord chinois/japonais (peu nombreuses, sans texte français officiel), puis anglais, les plus récentes d'abord."""
        sel = ("select=id,original_language,title_original,hazard_original,description_original,title_fr,hazard_fr,description_fr"
               "&order=publication_date.desc.nullslast")
        asia = self._req("GET", f"alerts?translation_status=eq.pending&original_language=in.(zh,ja)&{sel}&limit=300").json()
        rest = self._req("GET", f"alerts?translation_status=eq.pending&original_language=eq.en&{sel}&limit={limit}").json()
        return asia + rest

    def update_alert(self, alert_id: str, fields: dict) -> None:
        self._req("PATCH", f"alerts?id=eq.{alert_id}", json=fields)
