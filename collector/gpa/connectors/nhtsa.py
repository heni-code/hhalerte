"""Connecteur NHTSA (États-Unis) — rappels de véhicules, pneus, équipements et sièges auto.
Source : fichier plat officiel FLAT_RCL_POST_2010.zip (texte séparé par des tabulations, dates AAAAMMJJ, mis à jour
quotidiennement ; dictionnaire des champs : https://static.nhtsa.gov/odi/ffdd/rcl/RCL.txt).
Le fichier contient une ligne par campagne × modèle × année : on regroupe par numéro de campagne (CAMPNO)."""
from __future__ import annotations
import io, logging, re, zipfile
from datetime import date
from typing import Iterator

from .base import Connector, make_session, content_hash
from .util import parse_date, trunc
from ..classify import assess_risk

log = logging.getLogger("gpa.nhtsa")
URL = "https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip"
COLS = ["RECORD_ID", "CAMPNO", "MAKETXT", "MODELTXT", "YEARTXT", "MFGCAMPNO", "COMPNAME", "MFGNAME", "BGMAN", "ENDMAN",
        "RCLTYPECD", "POTAFF", "ODATE", "INFLUENCED_BY", "MFGTXT", "RCDATE", "DATEA", "RPNO", "FMVSS", "DESC_DEFECT",
        "CONEQUENCE_DEFECT", "CORRECTIVE_ACTION", "NOTES", "RCL_CMPT_ID", "MFR_COMP_NAME", "MFR_COMP_DESC",
        "MFR_COMP_PTNO", "DO_NOT_DRIVE", "PARK_OUTSIDE"]
CAMP = re.compile(r"^\d{2}[A-Z]\d{6}$")


def parse_flat(text: str) -> list[dict]:
    rows, bad = [], 0
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 24:
            bad += 1
            continue
        rows.append(dict(zip(COLS, (p.strip() for p in parts))))
    ok = [r for r in rows if CAMP.match(r["CAMPNO"])]
    if not rows or len(ok) < 0.8 * len(rows):
        sample = text[:300].replace("\t", " | ")
        raise ValueError(f"NHTSA : format du fichier plat non reconnu ({len(ok)}/{len(rows)} numéros de campagne valides ; début : {sample})")
    return ok


class NHTSAConnector(Connector):
    source_id = "nhtsa"

    def __init__(self, session=None):
        self.session = session or make_session()

    def _text(self) -> str:
        r = self.session.get(URL, timeout=300)
        r.raise_for_status()
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        name = next((n for n in zf.namelist() if n.lower().endswith(".txt")), None)
        if not name:
            raise ValueError(f"NHTSA : aucun fichier .txt dans l'archive ({zf.namelist()})")
        return zf.read(name).decode("latin-1")

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        groups: dict[str, list[dict]] = {}
        for row in parse_flat(self._text()):
            d = parse_date(row["RCDATE"])
            if d and since <= d <= until:
                groups.setdefault(row["CAMPNO"], []).append(row)
        log.info("NHTSA %s→%s : %d campagnes", since, until, len(groups))
        for camp, rows in groups.items():
            first = rows[0]
            fleet = sorted({(r["MAKETXT"], r["MODELTXT"], r["YEARTXT"]) for r in rows})
            yield {"campno": camp, "fleet": [list(f) for f in fleet][:60],
                   "components": sorted({r["COMPNAME"] for r in rows if r["COMPNAME"]})[:10],
                   **{k: first[k] for k in ("MFGNAME", "RCLTYPECD", "POTAFF", "RCDATE", "DESC_DEFECT", "CONEQUENCE_DEFECT",
                                            "CORRECTIVE_ACTION", "NOTES", "DO_NOT_DRIVE", "PARK_OUTSIDE")}}

    def normalize(self, raw: dict) -> dict:
        fleet = raw["fleet"]
        make, model, year = fleet[0]
        extra = len(fleet) - 1
        models = ", ".join(sorted({f"{m} {y}".strip() for _, m, y in fleet}))
        comp = (raw["components"][0].split(":")[0].capitalize() if raw["components"] else "défaut non précisé")
        title = f"{make} {model} {year}".strip() + (f" (+{extra} autres modèles ou années)" if extra > 0 else "") + f" : {comp}"
        conseq, desc = raw["CONEQUENCE_DEFECT"] or None, raw["DESC_DEFECT"] or None
        if raw["DO_NOT_DRIVE"].upper() == "Y" or raw["PARK_OUTSIDE"].upper() == "Y":
            risk, basis = "high", "Consigne « ne pas conduire » ou « stationner à l'extérieur » indiquée par la source — classification indicative"
        else:
            risk, basis = assess_risk(f"{conseq or ''} {desc or ''}")
            if risk == "low":     # tout rappel NHTSA concerne un défaut de sécurité : niveau minimal « moyen »
                risk, basis = "medium", "Rappel de sécurité NHTSA sans élément aggravant identifié : niveau moyen par défaut — classification indicative"
        d = parse_date(raw["RCDATE"])
        return {
            "source_record_id": raw["campno"],
            "title_original": trunc(title, 250),
            "product_name": trunc(f"{make} {models}", 300),
            "brand": make or None,
            "manufacturer": raw["MFGNAME"] or None,
            "model": trunc(models, 300),
            "country_origin": None,
            "country_published": "US",
            "publication_date": d.isoformat() if d else None,
            "sector": "toys_childcare" if raw["RCLTYPECD"] == "C" else "vehicles",
            "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": conseq, "description_original": desc,
            "measure_type": "recall",
            "measure_detail": trunc(raw["CORRECTIVE_ACTION"], 600),
            "official_url": f"https://www.nhtsa.gov/recalls?nhtsaId={raw['campno']}",
            "image_url": None,
            "original_language": "en",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
