"""Connecteur Safety Gate (UE, ex-RAPEX) — rapports hebdomadaires XML officiels de la Commission européenne.

Liste des rapports : https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/{langue}
Chaque entrée de la liste renvoie vers le XML détaillé d'une semaine (publication le vendredi).
On télécharge la version anglaise (la plus complète) et la version française (texte officiel, évite la
traduction automatique quand elle est disponible) et on les rapproche par numéro d'alerte.

Les noms de balises XML sont lus de façon tolérante (insensible à la casse, sans espace de noms) ; si le
format n'est pas reconnu, l'erreur affiche les balises trouvées pour permettre l'ajustement."""
from __future__ import annotations
import logging, re, time
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from typing import Iterator

from .base import Connector, make_session, content_hash
from ..classify import classify_sector, assess_risk

log = logging.getLogger("gpa.safety_gate")
LIST_URL = "https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/{lang}"

COUNTRIES = {
    "austria": "AT", "belgium": "BE", "bulgaria": "BG", "croatia": "HR", "cyprus": "CY", "czech republic": "CZ",
    "czechia": "CZ", "denmark": "DK", "estonia": "EE", "finland": "FI", "france": "FR", "germany": "DE",
    "greece": "GR", "hungary": "HU", "iceland": "IS", "ireland": "IE", "italy": "IT", "latvia": "LV",
    "liechtenstein": "LI", "lithuania": "LT", "luxembourg": "LU", "malta": "MT", "netherlands": "NL",
    "norway": "NO", "poland": "PL", "portugal": "PT", "romania": "RO", "slovakia": "SK", "slovenia": "SI",
    "spain": "ES", "sweden": "SE", "united kingdom": "GB", "northern ireland": "GB",
}
CATEGORY_SECTORS = [  # (fragment de catégorie Safety Gate en minuscules, secteur GPA)
    ("toy", "toys_childcare"), ("childcare", "toys_childcare"), ("cosmetic", "cosmetics"), ("chemical", "chemicals"),
    ("motor vehicle", "vehicles"), ("vehicle", "vehicles"), ("clothing", "textiles"), ("textile", "textiles"),
    ("fashion", "textiles"), ("furniture", "furniture_household"), ("machinery", "machinery"),
    ("personal protective", "ppe"), ("sport", "sports_leisure"), ("recreational", "sports_leisure"),
    ("gas appliance", "appliances"), ("electrical", "electrical_electronics"), ("lighting", "electrical_electronics"),
    ("food", "food"),
]
NO_VALUE = {"unknown", "not known", "n/a", "-", "not specified", "unbekannt"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(e: ET.Element) -> str:
    return (e.text or "").strip()


def _flat(elem: ET.Element) -> dict[str, str]:
    """Balises enfants -> texte (clés en minuscules). Les balises imbriquées sont concaténées par « ; »."""
    out: dict[str, str] = {}
    for ch in elem:
        key = _local(ch.tag).lower()
        if len(ch):
            val = "; ".join(t for t in (_text(d) for d in ch.iter() if d is not ch) if t)
        else:
            val = _text(ch)
        if val:
            out[key] = f"{out[key]}; {val}" if key in out else val
    return out


def _describe(root: ET.Element) -> str:
    tags = sorted({_local(e.tag) for e in root.iter()})[:40]
    return f"racine <{_local(root.tag)}>, balises : {', '.join(tags)}"


def _first(d: dict, *keys: str) -> str | None:
    for k in keys:
        v = d.get(k)
        if v and v.strip().lower() not in NO_VALUE:
            return v.strip()
    return None


def _title(d: dict) -> str | None:
    product, name = _first(d, "product"), _first(d, "name")
    if product and name and name.lower() != product.lower():
        return f"{product} – {name}"
    return product or name


def _risk(level: str | None, fallback_text: str) -> tuple[str, str]:
    lv = (level or "").lower()
    for needle, res in (("serious", "high"), ("high", "high"), ("medium", "medium"), ("low", "low")):
        if needle in lv:
            return res, f"Niveau « {level} » indiqué par Safety Gate, converti en niveau GPA ({res}) — classification indicative"
    return assess_risk(fallback_text)


def _sector(category: str | None, text: str) -> str:
    cat = (category or "").lower()
    for frag, sector in CATEGORY_SECTORS:
        if frag in cat:
            return sector
    return classify_sector(f"{category or ''} {text}")


def _measure_type(measures: str | None) -> str | None:
    m = (measures or "").lower()
    for needle, res in (("recall", "recall"), ("withdrawal", "withdrawal"), ("ban ", "ban"), ("warning", "warning")):
        if needle in m:
            return res
    return None


class SafetyGateConnector(Connector):
    source_id = "safety_gate"

    def __init__(self, session=None, delay: float = 1.0):
        self.session = session or make_session()
        self.delay = delay

    # ── téléchargement ──
    def _xml(self, url: str) -> ET.Element:
        r = self.session.get(url, timeout=120)
        r.raise_for_status()
        content = r.content
        head = content[:4000].lower()
        if b"<!doctype" in head or b"<!entity" in head:
            raise ValueError(f"XML refusé (déclaration DOCTYPE/ENTITY inattendue) : {url}")
        if self.delay:
            time.sleep(self.delay)
        return ET.fromstring(content)

    def _reports(self, lang: str) -> list[dict]:
        root = self._xml(LIST_URL.format(lang=lang))
        out = []
        for e in root.iter():
            if any(_local(c.tag).lower() == "url" for c in e):
                f = _flat(e)
                try:
                    d = date(int(f["year"]), int(f["month"]), int(f["day"]))
                except (KeyError, ValueError):
                    d = None
                out.append({"reference": f.get("reference", f["url"]), "url": f["url"], "date": d})
        if not out:
            raise ValueError(f"Safety Gate : liste des rapports illisible ({lang}) — {_describe(root)}")
        return out

    def _alerts(self, url: str) -> dict[str, dict]:
        root = self._xml(url)
        out: dict[str, dict] = {}
        for e in root.iter():
            if any(_local(c.tag).lower() == "casenumber" for c in e):
                f = _flat(e)
                if f.get("casenumber"):
                    out[f["casenumber"]] = f
        if not out:
            raise ValueError(f"Safety Gate : aucune alerte reconnue dans {url} — {_describe(root)}")
        return out

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        # La date de la liste XML peut précéder la mise en ligne : on revérifie toujours les 3 dernières semaines.
        # Les alertes déjà enregistrées ne sont pas dupliquées.
        since = since - timedelta(days=21)
        reports = self._reports("en")
        for r in sorted((r for r in reports if r["date"]), key=lambda r: r["date"], reverse=True)[:3]:
            log.info("Safety Gate, liste officielle : %s daté du %s", r["reference"], r["date"])
        en_reports = [r for r in reports if r["date"] is None or since <= r["date"] <= until]
        try:
            fr_reports = {r["reference"]: r for r in self._reports("fr")}
        except Exception as e:  # noqa: BLE001 — le français est un plus, pas une condition
            log.warning("Liste française indisponible, traduction automatique en secours : %s", e)
            fr_reports = {}
        seen: set[str] = set()
        for rep in sorted(en_reports, key=lambda r: r["date"] or date.min):
            en_alerts = self._alerts(rep["url"])
            fr_alerts: dict[str, dict] = {}
            if rep["reference"] in fr_reports:
                try:
                    fr_alerts = self._alerts(fr_reports[rep["reference"]]["url"])
                except Exception as e:  # noqa: BLE001
                    log.warning("Rapport %s : version française indisponible (%s)", rep["reference"], e)
            log.info("Safety Gate %s (%s) : %d alertes", rep["reference"], rep["date"], len(en_alerts))
            for case, en in en_alerts.items():
                if case in seen:
                    continue
                seen.add(case)
                yield {"case": case, "report": {"reference": rep["reference"], "date": rep["date"].isoformat() if rep["date"] else None},
                       "en": en, "fr": fr_alerts.get(case)}

    # ── normalisation ──
    def normalize(self, raw: dict) -> dict:
        en, fr = raw["en"], raw.get("fr") or {}
        danger, desc = _first(en, "danger"), _first(en, "description")
        category, measures = _first(en, "category"), _first(en, "measures")
        notifying = _first(en, "notifyingcountry")
        url = next((v for v in en.values() if "alertdetail" in v.lower() and v.lower().startswith("http")), None)
        pictures = re.findall(r"https?://[^\s;]+", en.get("pictures", "") or en.get("picture", ""))
        risk, basis = _risk(_first(en, "level"), " ".join(filter(None, [danger, _first(en, "risktype"), desc])))
        text = " ".join(filter(None, [_title(en), desc]))
        return {
            "source_record_id": raw["case"],
            "title_original": _title(en),
            "title_fr": _title(fr) if fr else None,
            "product_name": _first(en, "name", "product"),
            "brand": _first(en, "brand"),
            "manufacturer": None,
            "model": _first(en, "type_numberofmodel", "model"),
            "country_origin": _first(en, "countryoforigin"),
            "country_published": COUNTRIES.get((notifying or "").lower(), notifying),
            "publication_date": raw["report"]["date"],
            "sector": _sector(category, text),
            "risk_level": risk,
            "risk_level_basis": basis,
            "hazard_original": danger,
            "hazard_fr": _first(fr, "danger") if fr else None,
            "description_original": desc,
            "description_fr": _first(fr, "description") if fr else None,
            "measure_type": _measure_type(measures),
            "measure_detail": measures,
            "official_url": url,
            "image_url": pictures[0] if pictures else None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
