"""Usage :
  python -m market.run [--dry-run]
  python -m market.run --import annonces.csv --source UUID [--dry-run]
"""
import argparse
import logging
from datetime import datetime, timezone

from . import config, db
from .classify import classify
from .connectors import CONNECTORS
from .connectors.base import Unavailable
from .connectors.import_authorized import ImportConnector
from .deduplicate import deduplicate
from .normalize import normalize
from .validate import errors

log = logging.getLogger("market")


def now():
    return datetime.now(timezone.utc).isoformat()


def process(raws, source, existing):
    items = [classify(normalize(raw, source)) for raw in raws]
    valid = [i for i in items if not errors(i)]
    unique = deduplicate(valid, existing)
    log.info("%s : %d lues, %d valides, %d nouvelles", source["name"], len(items), len(valid), len(unique))
    return unique


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--import", dest="file")
    parser.add_argument("--source")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if bool(args.file) != bool(args.source):
        parser.error("--import et --source vont ensemble")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config.check()

    sources = [db.get_source(args.source)] if args.file else db.active_sources()
    if not sources:
        log.warning("Aucune source active dans marketplace_sources.")
    existing = db.recent_listings()
    failed = False

    for source in sources:
        started, status, count, message = now(), "success", 0, None
        try:
            connector = ImportConnector(args.file) if args.file else CONNECTORS[source["source_type"]]()
            new = process(connector.fetch(source), source, existing)
            existing += new
            count = len(new) if args.dry_run else db.insert_listings(new)
        except Unavailable as exc:
            status, message = "unavailable", str(exc)
            log.warning("%s : %s", source["name"], exc)
        except Exception as exc:  # une source en échec n'arrête pas les autres
            status, message, failed = "error", str(exc)[:500], True
            log.error("%s : %s", source["name"], exc)
        if not args.dry_run:
            db.log(source["id"], started, now(), status, count, message)

    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
