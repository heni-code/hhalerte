"""Test de la logique inserted/updated/ignored avec une base factice (aucun réseau)."""
import json
from datetime import date
from pathlib import Path

from gpa import run
from gpa.connectors.cpsc import CPSCConnector

SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "cpsc_sample.json").read_text())


class FakeConn(CPSCConnector):
    def __init__(self): pass
    def fetch(self, since, until): yield from SAMPLE


class FakeTr:
    def to_french(self, text, lang): return f"FR:{text}" if text else None
    def available(self): return True


class FakeDb:
    def __init__(self, existing=None):
        self._existing, self.written, self.logs = existing or {}, [], []
    def source(self, _): return None
    def existing(self, _s, _ids): return self._existing
    def upsert_alerts(self, rows):
        self.written = rows
        return [{"id": f"id{i}", "source_record_id": r["source_record_id"], "official_url": r["official_url"]}
                for i, r in enumerate(rows)]
    def upsert_alert_sources(self, rows): self.as_rows = rows
    def log_start(self, _): return "log1"
    def log_finish(self, _id, **f): self.logs.append(f)
    def touch_source(self, *_): pass


def test_first_run_inserts_all_and_translates(monkeypatch):
    monkeypatch.setitem(run.CONNECTORS, "cpsc", FakeConn)
    db = FakeDb()
    stats = run.collect("cpsc", db, FakeTr(), date(2026, 1, 1), date(2026, 3, 1))
    assert stats == {"found": 3, "inserted": 3, "updated": 0, "ignored": 0}
    assert db.written[0]["title_fr"].startswith("FR:") and db.written[0]["translation_status"] == "done"
    assert len(db.as_rows) == 3 and db.logs[-1]["status"] == "success"


def test_second_run_ignores_unchanged_and_updates_changed(monkeypatch):
    monkeypatch.setitem(run.CONNECTORS, "cpsc", FakeConn)
    c = CPSCConnector()
    existing = {"9001": {"id": "a", "content_hash": c.normalize(SAMPLE[0])["content_hash"]},
                "9002": {"id": "b", "content_hash": "old-hash"}}
    db = FakeDb(existing)
    stats = run.collect("cpsc", db, FakeTr(), date(2026, 1, 1), date(2026, 3, 1))
    assert stats == {"found": 3, "inserted": 1, "updated": 1, "ignored": 1}


def test_error_is_logged_and_raised(monkeypatch):
    class Boom(FakeConn):
        def fetch(self, s, u): raise RuntimeError("API down")
    monkeypatch.setitem(run.CONNECTORS, "cpsc", Boom)
    db = FakeDb()
    try:
        run.collect("cpsc", db, FakeTr(), date(2026, 1, 1), date(2026, 3, 1))
        assert False
    except RuntimeError:
        pass
    assert db.logs[-1]["status"] == "error" and "API down" in db.logs[-1]["error_message"]


def test_official_french_text_is_not_overwritten():
    row = {"original_language": "en", "title_original": "A.", "hazard_original": "B.", "description_original": "C.",
           "title_fr": "Officiel", "hazard_fr": None, "description_fr": None}
    run._translate_fields(row, FakeTr())
    assert row["title_fr"] == "Officiel" and row["hazard_fr"] == "FR:B." and row["translation_status"] == "done"
