"""Tests hors ligne. Les XML ci-dessous sont ÉCRITS À LA MAIN d'après les descriptions publiques du format :
ils ne sont pas une capture réelle. Le premier vrai test est l'exécution sur GitHub Actions."""
from datetime import date

import pytest

from gpa.connectors.safety_gate import SafetyGateConnector

LIST_EN = b"""<?xml version="1.0"?><weeklyReports>
<report><reference>Report-2026-47</reference><year>2026</year><month>11</month><day>20</day><week>47</week><URL>https://x/en/47</URL></report>
<report><reference>Report-2026-48</reference><year>2026</year><month>11</month><day>27</day><week>48</week><URL>https://x/en/48</URL></report>
<report><reference>Report-2026-49</reference><year>2026</year><month>12</month><day>4</day><week>49</week><URL>https://x/en/49</URL></report>
</weeklyReports>"""
LIST_FR = LIST_EN.replace(b"/en/", b"/fr/")
ALERTS_EN_48 = b"""<?xml version="1.0"?><notifications>
<notification><caseNumber>SR/00001/26</caseNumber><reference>https://ec.europa.eu/safety-gate-alerts/screen/webReport/alertDetail/111</reference>
<category>Toys</category><product>Balloons</product><name>Party balloons</name><brand>FRIGG</brand><type_numberOfModel>A7005</type_numberOfModel>
<riskType>Chemical</riskType><level>Serious risk</level><danger>The rubber releases nitrosamines.</danger><description>Set of 62 balloons.</description>
<measures>Category of measure(s): Recall of the product from end users</measures><notifyingCountry>Germany</notifyingCountry>
<countryOfOrigin>China</countryOfOrigin><pictures><picture>https://ec.europa.eu/safety-gate-alerts/public/api/notification/image/1</picture></pictures></notification>
<notification><caseNumber>SR/00002/26</caseNumber><category>Electrical appliances and equipment</category><product>Charger</product>
<level>Medium risk</level><danger>Risk of electric shock.</danger><notifyingCountry>Sweden</notifyingCountry><countryOfOrigin>Unknown</countryOfOrigin></notification>
</notifications>"""
ALERTS_FR_48 = """<?xml version="1.0"?><notifications>
<notification><caseNumber>SR/00001/26</caseNumber><category>Jouets</category><product>Ballons</product><name>Ballons de fête</name>
<danger>Le caoutchouc libère des nitrosamines.</danger></notification></notifications>""".encode("utf-8")


class Resp:
    def __init__(self, c): self.content = c
    def raise_for_status(self): pass


class Sess:
    def __init__(self, pages): self.pages, self.urls = pages, []
    def get(self, url, timeout=None):
        self.urls.append(url)
        return Resp(self.pages[url])


def conn(extra=None):
    pages = {"https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/en": LIST_EN,
             "https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/fr": LIST_FR,
             "https://x/en/48": ALERTS_EN_48, "https://x/fr/48": ALERTS_FR_48}
    pages.update(extra or {})
    s = Sess(pages)
    return SafetyGateConnector(s, delay=0), s


def test_fetch_filters_reports_by_date_and_merges_french():
    c, s = conn()
    out = list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))       # uniquement le rapport 48
    assert [o["case"] for o in out] == ["SR/00001/26", "SR/00002/26"]
    assert out[0]["fr"]["danger"].startswith("Le caoutchouc") and out[1]["fr"] is None
    assert not any("/49" in u or "/47" in u for u in s.urls)


def test_normalize_maps_fields_and_keeps_official_french():
    c, _ = conn()
    raw = list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))
    a = c.normalize(raw[0])
    assert a["source_record_id"] == "SR/00001/26" and a["publication_date"] == "2026-11-27"
    assert a["title_original"] == "Balloons – Party balloons" and a["title_fr"] == "Ballons – Ballons de fête"
    assert a["brand"] == "FRIGG" and a["model"] == "A7005" and a["country_origin"] == "China"
    assert a["country_published"] == "DE" and a["sector"] == "toys_childcare"
    assert a["risk_level"] == "high" and "Serious risk" in a["risk_level_basis"]
    assert a["measure_type"] == "recall" and a["official_url"].endswith("/alertDetail/111")
    assert a["image_url"].endswith("/image/1") and a["hazard_fr"].startswith("Le caoutchouc")
    assert a["description_fr"] is None            # absent du XML français -> traduit automatiquement ensuite


def test_missing_values_stay_none():
    c, _ = conn()
    a = c.normalize(list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))[1])
    assert a["brand"] is None and a["country_origin"] is None and a["official_url"] is None and a["image_url"] is None
    assert a["risk_level"] == "medium" and a["country_published"] == "SE" and a["sector"] == "electrical_electronics"


def test_french_failure_is_not_fatal():
    c, s = conn()
    s.pages.pop("https://x/fr/48")
    assert len(list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))) == 2


def test_unrecognised_xml_gives_diagnostic():
    c, _ = conn({"https://x/en/48": b"<root><foo><bar>1</bar></foo></root>"})
    with pytest.raises(ValueError, match="balises"):
        list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))


def test_doctype_rejected():
    c, _ = conn({"https://x/en/48": b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>'})
    with pytest.raises(ValueError, match="DOCTYPE"):
        list(c.fetch(date(2026, 11, 25), date(2026, 11, 30)))
