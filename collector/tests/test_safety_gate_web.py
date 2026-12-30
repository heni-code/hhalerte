"""Données écrites à la main d'après la structure lue par le connecteur (pas une capture réelle)."""
from gpa.connectors.safety_gate_web import SafetyGateWebConnector, official_risk_types


def alert(types):
    return {"id": 10120435, "reference": "A12/00123/26", "publicationDate": "2026-12-26T00:00:00",
            "notificationType": {"code": "A12"}, "country": {"name": "Germany"},
            "product": {"productCategory": {"name": "ELECTRICAL_APPLIANCES"}, "photos": [], "brands": [{"brand": "Acme"}],
                        "versions": [{"language": {"key": "EN"}, "name": "Charger", "description": "USB charger"}]},
            "risk": {"riskType": [{"name": t} for t in types],
                     "versions": [{"language": {"key": "EN"}, "riskDescription": "Substances harmful to the environment"}]},
            "measureTaken": {"measures": []}}


def norm(types):
    return SafetyGateWebConnector(session=object(), delay=0).normalize({"en": alert(types), "fr": None})


def test_official_types_translated_and_deduplicated():
    assert official_risk_types({"riskType": [{"name": "ENVIRONMENT"}, {"name": "Chemical"}, {"name": "environment"}]}) == ["Environnement", "Chimique"]
    assert official_risk_types({"riskType": [{"name": "SOMETHING_NEW"}]}) == ["Something new"]       # inconnu : conservé tel quel
    assert official_risk_types({}) == []


def test_official_type_is_stored_and_changes_the_hash():
    a = norm(["ENVIRONMENT"])
    assert a["risk_level_basis"].endswith("Type de risque officiel : Environnement")
    assert a["content_hash"] != norm([])["content_hash"]            # les alertes existantes seront mises à jour
    assert "Type de risque officiel" not in norm([])["risk_level_basis"]


# ───────── tolérance aux alertes illisibles ─────────
from datetime import date
import pytest


class _Resp:
    def __init__(self, data=None, bad=False): self._d, self.bad = data, bad
    def raise_for_status(self): pass
    def json(self):
        if self.bad: raise ValueError("Réponse non JSON de https://x (HTTP 200, text/html) : '<html>'")
        return self._d


class _Sess:
    def __init__(self, ids, bad_ids):
        self.ids, self.bad = ids, set(bad_ids)
    def post(self, url, json=None, timeout=None):
        items = [{"id": i, "publicationDate": "2026-12-26T00:00:00"} for i in self.ids] if json["page"] == "0" else []
        return _Resp({"content": items})
    def get(self, url, params=None, timeout=None):
        nid = int(url.rsplit("/", 1)[1])
        return _Resp(bad=nid in self.bad) if nid in self.bad else _Resp(alert(["FIRE"]) | {"id": nid})


def test_one_unreadable_alert_does_not_fail_the_source():
    c = SafetyGateWebConnector(session=_Sess([1, 2, 3], bad_ids=[2]), delay=0)
    assert len(list(c.fetch(date(2026, 12, 1), date(2026, 12, 31)))) == 2


def test_too_many_unreadable_alerts_fail_loudly():
    c = SafetyGateWebConnector(session=_Sess(list(range(1, 9)), bad_ids=range(1, 9)), delay=0)
    with pytest.raises(RuntimeError, match="illisibles"):
        list(c.fetch(date(2026, 12, 1), date(2026, 12, 31)))
