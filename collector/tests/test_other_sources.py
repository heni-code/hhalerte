"""Tests hors ligne des connecteurs Santé Canada, FDA, NHTSA et Product Safety Australia.
Les données ci-dessous sont ÉCRITES À LA MAIN d'après les descriptions publiques des formats : ce ne sont pas des captures
réelles. Le premier vrai test est l'exécution manuelle sur GitHub Actions."""
import io, json, zipfile
from datetime import date

import pytest

from gpa.connectors.fda import FDAConnector
from gpa.connectors.health_canada import HealthCanadaConnector, URL_EN, URL_FR
from gpa.connectors.nhtsa import NHTSAConnector, COLS, URL as NHTSA_URL
from gpa.connectors.product_safety_au import ProductSafetyAUConnector, FEED
from gpa.connectors.util import redact, level_from_class, strip_html


class Resp:
    def __init__(self, content=b"", data=None, status=200):
        self.content, self._d, self.status_code = content, data, status
    def raise_for_status(self):
        if self.status_code >= 400: raise RuntimeError(self.status_code)
    def json(self): return self._d


class Sess:
    def __init__(self, handler): self.h, self.calls = handler, []
    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.h(url, params)


# ───────── utilitaires ─────────
def test_util():
    assert "[e-mail retiré]" in redact("Écrire à jean@exemple.ca") and "[numéro retiré]" in redact("Appeler 613-555-0100")
    assert level_from_class("Class 1") == "high" and level_from_class("Type II") == "medium" and level_from_class("Class III") == "low"
    assert level_from_class("n/a") is None and strip_html("<p>a &amp; b<br>c</p>") == "a & b\nc"


# ───────── Santé Canada ─────────
EN = [
 {"NID": "100", "Title": "Acme Toy recalled due to choking hazard", "Organization": "Consumer product safety", "Product": "Acme Toy 5000",
  "Issue": "Choking hazard", "Category": "Toys", "Recall class": "Class 1", "Last updated": "2026-12-01", "Archived": "No",
  "URL": "https://recalls-rappels.canada.ca/en/alert-recall/acme-toy", "What to do": "Stop using. Call 1-800-555-0199 or write a@b.ca"},
 {"NID": "101", "Title": "Old notice", "Last updated": "2026-01-02", "Archived": "Yes", "URL": "/x"},
 {"NID": "102", "Title": "Out of range", "Last updated": "2025-05-05", "Archived": "No"},
 {"NID": "103", "Title": "Canned fish recalled", "Organization": "Canadian Food Inspection Agency", "Category": "Food",
  "Issue": "Listeria", "Last updated": "2026-12-03", "Archived": "No", "URL": "/en/alert-recall/fish"},
]
FR = [{"NID": "100", "Titre": "Le jouet Acme est rappelé : risque d'étouffement", "Problème": "Risque d'étouffement",
       "Quoi faire": "Cessez l'utilisation."}]


def hc():
    def h(url, params):
        return Resp(data={"results": EN} if url == URL_EN else FR)
    return HealthCanadaConnector(Sess(h))


def test_health_canada_filters_and_maps():
    c = hc()
    out = list(c.fetch(date(2026, 11, 1), date(2026, 12, 31)))
    assert [o["id"] for o in out] == ["100", "103"]
    a = c.normalize(out[0])
    assert a["title_fr"].startswith("Le jouet") and a["hazard_fr"] == "Risque d'étouffement"
    assert a["risk_level"] == "high" and "Class 1" in a["risk_level_basis"] and a["sector"] == "toys_childcare"
    assert a["country_published"] == "CA" and a["publication_date"] == "2026-12-01"
    assert a["measure_detail"] == "Cessez l'utilisation."          # texte français officiel, sans coordonnées
    b = c.normalize(out[1])
    assert b["sector"] == "food" and b["official_url"] == "https://recalls-rappels.canada.ca/en/alert-recall/fish"
    assert b["title_fr"] is None and b["risk_level"] in ("high", "medium", "low")


def test_health_canada_redacts_contact_details_without_french():
    c = HealthCanadaConnector(Sess(lambda u, p: Resp(data=EN if u == URL_EN else [])))
    raw = next(iter(c.fetch(date(2026, 11, 1), date(2026, 12, 31))))
    assert "555" not in c.normalize(raw)["measure_detail"] and "a@b.ca" not in c.normalize(raw)["measure_detail"]


def test_health_canada_unknown_format_gives_diagnostic():
    c = HealthCanadaConnector(Sess(lambda u, p: Resp(data=[{"foo": 1, "bar": 2}])))
    with pytest.raises(ValueError, match="Clés trouvées"):
        list(c.fetch(date(2026, 1, 1), date(2026, 12, 31)))


# ───────── FDA ─────────
FDA_REC = {"recall_number": "F-0001-2026", "event_id": "9", "status": "Ongoing", "classification": "Class I",
           "product_description": "Peanut butter cookies, 12 oz bag", "reason_for_recall": "Undeclared milk allergen",
           "recalling_firm": "Cookie Co", "country": "United States", "report_date": "20261104",
           "voluntary_mandated": "Voluntary: Firm initiated", "product_quantity": "100 cases", "distribution_pattern": "CA, NV"}


def test_fda_fetch_paginates_and_handles_404():
    def h(url, params):
        if "food" in url and params["skip"] == 0 and params["search"].startswith("report_date:[20261101"):
            return Resp(data={"meta": {"results": {"total": 1}}, "results": [FDA_REC]})
        return Resp(status=404)
    c = FDAConnector(Sess(h), delay=0)
    out = list(c.fetch(date(2026, 11, 1), date(2026, 11, 30)))
    assert len(out) == 1 and out[0]["kind"] == "food"
    a = c.normalize(out[0])
    assert a["source_record_id"] == "food:F-0001-2026" and a["risk_level"] == "high" and a["sector"] == "food"
    assert a["manufacturer"] == "Cookie Co" and a["publication_date"] == "2026-11-04" and a["hazard_original"] == "Undeclared milk allergen"
    assert "recall_number:%22F-0001-2026%22" in a["official_url"]


def test_fda_unexpected_response_fails_loudly():
    c = FDAConnector(Sess(lambda u, p: Resp(data={"oops": 1})), delay=0)
    with pytest.raises(ValueError, match="inattendue"):
        list(c.fetch(date(2026, 11, 1), date(2026, 11, 30)))


# ───────── NHTSA ─────────
def nhtsa_zip(rows):
    lines = []
    for r in rows:
        v = {k: "" for k in COLS}
        v.update(r)
        lines.append("\t".join(v[k] for k in COLS))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("FLAT_RCL_POST_2010.txt", "\n".join(lines))
    return buf.getvalue()


ROWS = [
 {"CAMPNO": "26V100000", "MAKETXT": "BMW", "MODELTXT": "X5", "YEARTXT": "2025", "COMPNAME": "SERVICE BRAKES, HYDRAULIC", "MFGNAME": "BMW of North America",
  "RCLTYPECD": "V", "RCDATE": "20261110", "DESC_DEFECT": "Pump may fail.", "CONEQUENCE_DEFECT": "Loss of braking increases the risk of a crash.",
  "CORRECTIVE_ACTION": "Dealers will replace the pump.", "DO_NOT_DRIVE": "N", "PARK_OUTSIDE": "N"},
 {"CAMPNO": "26V100000", "MAKETXT": "BMW", "MODELTXT": "X6", "YEARTXT": "2025", "COMPNAME": "SERVICE BRAKES, HYDRAULIC", "RCLTYPECD": "V", "RCDATE": "20261110"},
 {"CAMPNO": "26C001000", "MAKETXT": "KidSafe", "MODELTXT": "Seat1", "YEARTXT": "2026", "COMPNAME": "CHILD SEAT", "RCLTYPECD": "C", "RCDATE": "20261115",
  "CONEQUENCE_DEFECT": "Battery may overheat and cause a fire.", "DO_NOT_DRIVE": "N", "PARK_OUTSIDE": "Y"},
 {"CAMPNO": "20V999000", "MAKETXT": "OLD", "MODELTXT": "M", "YEARTXT": "2020", "RCDATE": "20200101"},
]


def test_nhtsa_groups_by_campaign_and_maps():
    c = NHTSAConnector(Sess(lambda u, p: Resp(content=nhtsa_zip(ROWS))))
    out = list(c.fetch(date(2026, 11, 1), date(2026, 11, 30)))
    assert sorted(o["campno"] for o in out) == ["26C001000", "26V100000"]
    bmw = c.normalize(next(o for o in out if o["campno"] == "26V100000"))
    assert bmw["brand"] == "BMW" and bmw["sector"] == "vehicles" and bmw["risk_level"] == "medium"
    assert "+1 autres" in bmw["title_original"] and bmw["official_url"].endswith("nhtsaId=26V100000")
    seat = c.normalize(next(o for o in out if o["campno"] == "26C001000"))
    assert seat["sector"] == "toys_childcare" and seat["risk_level"] == "high"


def test_nhtsa_bad_format_gives_diagnostic():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("x.txt", "a\tb\tc\n" * 5)
    c = NHTSAConnector(Sess(lambda u, p: Resp(content=buf.getvalue())))
    with pytest.raises(ValueError, match="non reconnu"):
        list(c.fetch(date(2026, 1, 1), date(2026, 12, 31)))


# ───────── Product Safety Australia ─────────
RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Recalls</title>
<item><title>Acme baby cot recalled</title><link>https://www.productsafety.gov.au/recalls/acme-baby-cot</link>
<guid>acme-1</guid><pubDate>Mon, 07 Dec 2026 10:00:00 +1100</pubDate><description>&lt;p&gt;The cot can collapse, risk of injury.&lt;/p&gt;</description></item>
<item><title>Old item</title><link>https://www.productsafety.gov.au/recalls/old</link><pubDate>Mon, 05 Jan 2026 10:00:00 +1100</pubDate></item>
</channel></rss>"""
EMPTY = b'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title></channel></rss>'


def test_australia_rss_dedup_sector_and_paging():
    def h(url, params):
        if params.get("page"):
            return Resp(content=RSS)                  # la pagination est ignorée par le serveur : on doit s'arrêter
        if params.get("f[]") == "field_psa_product_category:10001":
            return Resp(content=RSS)
        return Resp(content=RSS)
    s = Sess(h)
    c = ProductSafetyAUConnector(s, delay=0)
    out = list(c.fetch(date(2026, 12, 1), date(2026, 12, 31)))
    assert len(out) == 1                              # même lien trouvé dans tous les flux
    a = c.normalize(out[0])
    assert a["sector"] == "toys_childcare" and a["country_published"] == "AU" and a["publication_date"] == "2026-12-07"
    assert a["official_url"].endswith("acme-baby-cot") and a["description_original"].startswith("The cot can collapse")
    assert len(s.calls) <= 16 * 2 + 1                 # pas de boucle infinie de pages


def test_australia_empty_feed_is_not_fatal():
    c = ProductSafetyAUConnector(Sess(lambda u, p: Resp(content=EMPTY)), delay=0)
    assert list(c.fetch(date(2026, 12, 1), date(2026, 12, 31))) == []
