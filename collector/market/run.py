"""Point d'entrée du collecteur.
  python -m gpa.run --source cpsc                 # incrémental depuis la dernière collecte réussie
  python -m gpa.run --source cpsc --since 2026-01-01   # historique
  python -m gpa.run --source cpsc --dry-run       # aucun accès à la base
"""
from __future__ import annotations
import re
import argparse, logging, os, sys
from datetime import date, datetime, timedelta, timezone

from .connectors.cpsc import CPSCConnector
from .connectors.safety_gate import SafetyGateConnector
from .connectors.health_canada import HealthCanadaConnector
from .connectors.fda import FDAConnector
from .connectors.nhtsa import NHTSAConnector
from .connectors.product_safety_au import ProductSafetyAUConnector
from .connectors.rappelconso import RappelConsoConnector
from .connectors.opss import OPSSConnector
from .connectors.oecd import OECDConnector
from .connectors.samr import SAMRConnector
from .connectors.meti import METIConnector
try:  # dernières alertes du site Safety Gate, si le fichier est présent
    from .connectors.safety_gate_web import SafetyGateWebConnector as SafetyGateConnector
except ImportError:
    pass
from .db import Db
from .translate import Translator

CONNECTORS = {"cpsc": CPSCConnector, "safety_gate": SafetyGateConnector, "health_canada": HealthCanadaConnector,
              "fda": FDAConnector, "nhtsa": NHTSAConnector, "product_safety_au": ProductSafetyAUConnector,
              "rappelconso": RappelConsoConnector, "opss": OPSSConnector,
              "oecd": OECDConnector, "samr": SAMRConnector,
              "meti": METIConnector}
HISTORY_START = date(2026, 1, 1)
OVERLAP_DAYS = 3          # on relit quelques jours pour rattraper les publications tardives
log = logging.getLogger("gpa")


CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def _translate_fields(row: dict, tr: Translator) -> None:
    lang = row.get("original_language")
    if lang not in ("en", "zh", "ja"):
        row["translation_status"] = "not_needed" if lang == "fr" else "pending"
        return
    complete = True
    for orig, fr in (("title_original", "title_fr"), ("hazard_original", "hazard_fr"),
                     ("description_original", "description_fr")):
        if not row.get(orig):
            continue
        if not row.get(fr):                      # texte français officiel absent -> traduction automatique
            row[fr] = tr.to_french(row[orig], lang)
        complete = complete and row.get(fr) is not None
    name = row.get("product_name")
    if lang in ("zh", "ja") and name and CJK.search(name):   # l'original reste dans raw_data
        t = tr.to_french(name, lang)
        if t:
            row["product_name"] = t
        complete = complete and bool(t)
    row["translation_status"] = "done" if complete else "pending"


def collect(source_id: str, db: Db | None, tr: Translator, since: date | None, until: date) -> dict:
    conn = CONNECTORS[source_id]()
    if since is None:
        src = db.source(source_id) if db else None
        last = src and src.get("last_successful_collection")
        since = (datetime.fromisoformat(last).date() - timedelta(days=OVERLAP_DAYS)) if last else HISTORY_START
    stats = {"found": 0, "inserted": 0, "updated": 0, "ignored": 0}
    log_id = db.log_start(source_id) if db else None
    try:
        rows = []
        for raw in conn.fetch(since, until):
            row = conn.normalize(raw)
            row["source_id"] = source_id
            rows.append(row)
        stats["found"] = len(rows)
        if db is None:
            for r in rows[:3]:
                print({k: r[k] for k in ("source_record_id", "title_original", "sector", "risk_level", "publication_date")})
            return stats
        existing = db.existing(source_id, [r["source_record_id"] for r in rows])
        to_write = []
        for r in rows:
            old = existing.get(r["source_record_id"])
            if old and old["content_hash"] == r["content_hash"]:
                stats["ignored"] += 1
                continue
            stats["updated" if old else "inserted"] += 1
            _translate_fields(r, tr)
            r["collection_date"] = datetime.now(timezone.utc).isoformat()
            to_write.append(r)
        # lignes homogènes (PostgREST exige les mêmes clés)
        keys = set().union(*(r.keys() for r in to_write)) if to_write else set()
        to_write = [{k: r.get(k) for k in keys} for r in to_write]
        saved = db.upsert_alerts(to_write) if to_write else []
        db.upsert_alert_sources([{"alert_id": a["id"], "source_id": source_id,
                                  "source_record_id": a["source_record_id"], "official_url": a.get("official_url")}
                                 for a in saved])
        db.touch_source(source_id, datetime.now(timezone.utc).isoformat())
        db.log_finish(log_id, status="success", end_time=datetime.now(timezone.utc).isoformat(),
                      records_found=stats["found"], records_inserted=stats["inserted"],
                      records_updated=stats["updated"], records_ignored=stats["ignored"])
        return stats
    except Exception as e:  # noqa: BLE001
        if db and log_id:
            db.log_finish(log_id, status="error", end_time=datetime.now(timezone.utc).isoformat(),
                          records_found=stats["found"], error_message=str(e)[:1000])
        raise


def retranslate_pending(db: Db, tr: Translator) -> int:
    """Complète les traductions manquantes (sans jamais écraser un texte français déjà présent)."""
    if not tr.available():
        return 0
    n = 0
    for a in db.pending_translations():
        upd, complete = {}, True
        name, lang = a.get("product_name"), a.get("original_language")
        if lang in ("zh", "ja") and name and CJK.search(name):
            t = tr.to_french(name, lang)
            if t:
                upd["product_name"] = t
            else:
                complete = False
        for orig, fr in (("title_original", "title_fr"), ("hazard_original", "hazard_fr"),
                         ("description_original", "description_fr")):
            if not a.get(orig):
                continue
            if a.get(fr):
                continue
            t = tr.to_french(a[orig], a.get("original_language") or "en")
            if t is None:
                complete = False
            else:
                upd[fr] = t
        if complete:
            upd["translation_status"] = "done"
        if upd:
            db.update_alert(a["id"], upd)
            n += complete
    return n


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="all", help="cpsc | safety_gate | health_canada | fda | nhtsa | product_safety_au | rappelconso | opss | oecd | samr | meti | all")
    p.add_argument("--since", type=date.fromisoformat)
    p.add_argument("--until", type=date.fromisoformat, default=date.today())
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-translate", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db = None if a.dry_run else Db(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    tr = Translator()
    if a.no_translate or a.dry_run:
        tr.to_french = lambda *_a, **_k: None  # type: ignore[method-assign]
        tr.available = lambda: False           # type: ignore[method-assign]

    failed = False
    for sid in (CONNECTORS if a.source == "all" else [a.source]):
        if a.source == "all" and db is not None:
            src = db.source(sid)
            if src is None or not src.get("active", True):
                log.info("[%s] source désactivée dans l'administration : ignorée", sid)
                continue
        try:
            log.info("[%s] %s", sid, collect(sid, db, tr, a.since, a.until))
        except Exception:  # noqa: BLE001 — une source en panne n'arrête pas les autres
            log.exception("[%s] échec de la collecte", sid)
            failed = True
    if db and not a.no_translate:
        log.info("Traductions rattrapées : %d", retranslate_pending(db, tr))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
