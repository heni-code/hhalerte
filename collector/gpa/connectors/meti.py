"""Connecteur METI (Japon) : tableau daté des rappels de produits de consommation (page publique, en japonais).
Pas d'API : si la mise en page change, la collecte échoue avec un message explicite."""
from __future__ import annotations
import html, logging, re
from datetime import date, timedelta
from typing import Iterator
from urllib.parse import urljoin

from .base import Connector, make_session, content_hash
from .util import strip_html

log = logging.getLogger("gpa.meti")
URL = "https://www.meti.go.jp/product_safety/recall/"
ROW = re.compile(r"<tr\b.*?</tr>", re.S | re.I)
CELL = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.S | re.I)
HREF = re.compile(r"href=[\"']([^\"'#]+)", re.I)
DATE = re.compile(r"(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日")
HIGH = re.compile("火災|発火|出火|爆発|感電|窒息|死亡|焼損")
MEDIUM = re.compile("やけど|火傷|けが|怪我|負傷|発煙|発熱|破損|転倒|落下|誤飲")
MOTS = (("toys_childcare", "玩具|乳|幼児|ベビー|ぬいぐるみ|子供"), ("vehicles", "自動車"),
        ("sports_leisure", "自転車|バット|登山|テント|ゴルフ"), ("appliances", "掃除機|洗濯|冷蔵|扇風機|ストーブ|ケトル|こたつ|ヒーター|エアコン"),
        ("electrical_electronics", "電池|充電|電源|アダプター|バッテリー|照明|LED|パソコン|スピーカー|イヤホン"),
        ("textiles", "衣類|靴|サンダル|服|手袋"), ("furniture_household", "椅子|ベッド|テーブル|鍋|水筒|カップ|家具"),
        ("chemicals", "洗剤|接着剤|スプレー"), ("ppe", "ヘルメット|マスク"))


def _text(s: str) -> str:
    return " ".join(html.unescape(strip_html(s) or "").split())


class METIConnector(Connector):
    source_id = "meti"

    def __init__(self, session=None):
        self.session = session or make_session()

    def _page(self, url: str) -> str:
        r = self.session.get(url, timeout=90)
        r.raise_for_status()
        r.encoding = "utf-8"
        return r.text

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        page = self._page(URL)
        start = since - timedelta(days=30)          # fiches parfois mises en ligne après la date du rappel
        readable = 0
        seen: set[str] = set()
        for row in ROW.findall(page):
            cells = CELL.findall(row)
            if len(cells) < 3:
                continue
            m, link = DATE.search(_text(cells[0])), HREF.search(cells[1])
            if not (m and link):
                continue
            readable += 1
            d = date(int(m[1]), int(m[2]), int(m[3]))
            url = urljoin(URL, link.group(1))
            product, company = _text(cells[1]), _text(cells[2])
            key = f"{url}|{d.isoformat()}|{product}"
            if key in seen or not (start <= d <= until):
                continue
            seen.add(key)
            body = ""
            if url.startswith(URL) and url.endswith((".html", ".htm")):
                try:
                    body = _text(self._page(url))
                except Exception as e:  # noqa: BLE001
                    log.warning("METI : détail illisible %s (%s)", url, str(e)[:100])
            pos = body.find(company)
            yield {"key": key, "url": url, "product": product, "company": company, "date": d.isoformat(),
                   "body": body[max(pos, 0):max(pos, 0) + 3000]}
        log.info("METI : %d lignes lues, %d dans la période", readable, len(seen))
        if not readable:
            raise ValueError("METI : tableau non reconnu (la page a sans doute changé)")

    def normalize(self, raw: dict) -> dict:
        product, company = raw["product"], raw["company"]
        title = f"{product}（{company}）"
        sector = next((s for s, rx in MOTS if re.search(rx, product)), "other")
        risk, basis = "low", "Règle GPA v1 (japonais) : aucun terme de danger grave identifié → faible"
        for level, rx, fr in (("high", HIGH, "élevé"), ("medium", MEDIUM, "moyen")):
            m = rx.search(raw.get("body", ""))
            if m:
                risk, basis = level, f"Règle GPA v1 (japonais) : terme « {m.group(0)} » détecté → {fr}"
                break
        return {
            "source_record_id": raw["key"],
            "title_original": title[:300], "product_name": product[:300],
            "brand": None, "manufacturer": company[:300], "model": None, "country_origin": None,
            "country_published": "JP", "publication_date": raw["date"],
            "sector": sector, "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": None, "description_original": None,
            "measure_type": "recall", "measure_detail": None,
            "official_url": raw["url"], "image_url": None,
            "original_language": "ja",
            "raw_data": raw, "content_hash": content_hash(raw),
        }
