import json
from datetime import date
from pathlib import Path

import pytest

from gpa.classify import assess_risk, classify_sector
from gpa.connectors.cpsc import CPSCConnector, windows

SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "cpsc_sample.json").read_text())


def test_windows_cover_range_without_gaps():
    ws = list(windows(date(2026, 1, 1), date(2026, 3, 15), 31))
    assert ws[0][0] == date(2026, 1, 1) and ws[-1][1] == date(2026, 3, 15)
    for (_, e), (s, _) in zip(ws, ws[1:]):
        assert (s - e).days == 1


def test_normalize_full_record():
    n = CPSCConnector().normalize(SAMPLE[0])
    assert n["source_record_id"] == "9001"
    assert n["publication_date"] == "2026-01-15"
    assert n["manufacturer"] == "Acme Toys Inc."
    assert n["country_origin"] == "China"
    assert n["model"] == "AP-100"
    assert n["sector"] == "toys_childcare"
    assert n["risk_level"] == "high" and "strangulation" in n["risk_level_basis"]
    assert n["official_url"].startswith("https://www.cpsc.gov/")
    assert n["raw_data"] == SAMPLE[0]          # contenu brut conservé intact
    assert "Refund" in n["measure_detail"]


def test_normalize_missing_fields_stay_none_not_invented():
    n = CPSCConnector().normalize(SAMPLE[2])
    assert n["manufacturer"] is None and n["brand"] is None and n["image_url"] is None
    assert n["country_origin"] is None and n["hazard_original"] is None
    assert n["risk_level"] == "low"


def test_classification_rules():
    assert classify_sector("Brightco 10ft Extension Cord") == "electrical_electronics"
    assert classify_sector("something unrelated") == "other"
    assert assess_risk("can overheat, fire hazard")[0] == "high"
    assert assess_risk("risk of laceration")[0] == "medium"


def test_hash_changes_when_content_changes():
    c = CPSCConnector()
    a = c.normalize(SAMPLE[1])["content_hash"]
    changed = dict(SAMPLE[1], Title="Changed")
    assert a != c.normalize(changed)["content_hash"]
    assert a == c.normalize(SAMPLE[1])["content_hash"]


class FakeResp:
    def __init__(self, data): self._d = data
    def raise_for_status(self): pass
    def json(self): return self._d


class FakeSession:
    def __init__(self, data): self.data, self.calls = data, []
    def get(self, url, params=None, timeout=None):
        self.calls.append(params)
        return FakeResp(self.data)


def test_fetch_dedups_across_windows_and_queries_each_window():
    s = FakeSession(SAMPLE)
    out = list(CPSCConnector(s).fetch(date(2026, 1, 1), date(2026, 3, 15)))
    assert len(s.calls) == 3                  # 3 fenêtres de 31 jours max
    assert len(out) == 3                      # mêmes RecallID renvoyés 3 fois → dédoublonnés
    assert s.calls[0]["RecallDateStart"] == "2026-01-01"


def test_fetch_rejects_unexpected_payload():
    with pytest.raises(ValueError):
        list(CPSCConnector(FakeSession({"error": "x"})).fetch(date(2026, 1, 1), date(2026, 1, 5)))
