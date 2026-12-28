"""Connecteur SAMR / DPRC (Chine) : lit la page publique « 安全信息 » (rappels récents de chaque rubrique).
Pas d'API : si la mise en page du site change, la collecte échoue avec un message explicite."""
from __future__ import annotations
import html, logging, re
from datetime import date
from typing import Iterator
from urllib.parse import urljoin

from .base import Connector, make_session, content_hash
from .util import parse_date, strip_html
from ..classify import classify_sector

log = logging.getLogger("gpa.samr")
URL = "https://www.samrdprc.org.cn/zhxx/"
LINK = re.compile(r"<a\b[^>]*?href=[\"']([^\"']*/art/\d{4}/art_\w+\.html)[^\"']*[\"'][^>]*>(.*?)</a>", re.S | re.I)
DATE = re.compile(r"20\d\d-\d\d-\d\d")
HIGH = re.compile("起火|火灾|爆炸|触电|电击|窒息|勒颈|溺|死亡")
MEDIUM = re.compile("烫伤|划伤|割伤|刺伤|跌落|摔|受伤|伤害|超标|吞咽|误吞|中毒")
RUBRIQUES = {"jdczh": "vehicles", "spzh": "food"}
MOTS = (("toys_childcare", "玩具|儿童|婴"), ("electrical_electronics", "飞行器|无人机|电源|充电|插座|灯"),
        ("appliances", "空调|风扇|电器|取暖|冰箱|洗衣机"), ("sports_leisure", "球|健身|自行车"),
        ("textiles", "鞋|服|衣|马甲"), ("furniture_household", "椅|桌|家具|杯|碗|盘|架"),
        ("cosmetics", "化妆|洗发|洁面"), ("ppe", "安全帽|口罩|手套"), ("chemicals", "洗涤|洗洁精"),
        ("machinery", "电梯|索道|储气罐|起重"))


class SAMRConnector(Connector):
    source_id = "samr"

    def __init__(self, session=None):
        self.session = session or make_session()

    def _page(self, url: str) -> str:
        r = self.session.get(url, timeout=90)
        r.raise_for_status()
        r.encoding = "utf-8"
        return r.text

    def fetch(self, since: date, until: date) -> Iterator[dict]:
        page = self._page(URL)
        found = 0
        seen: set[str] = set()
        matches = list(LINK.finditer(page))
        for i, m in enumerate(matches):
            url = urljoin(URL, m.group(1))
            title = html.unescape(strip_html(m.group(2)) or "").strip()
            if "/fzlm/" in url or url in seen or not title or "召回" not in title:
                continue
            end = matches[i + 3].start() if i + 3 < len(matches) else len(page)
            d = DATE.search(page, m.end(), min(end, m.end() + 1500))
            if not d:
                continue
            found += 1
            seen.add(url)
            day = parse_date(d.group(0))
            if day and since <= day <= until:
                body = ""
                try:                                    # texte de l'avis, pour évaluer le danger
                    body = strip_html(self._page(url)) or ""
                except Exception as e:  # noqa: BLE001
                    log.warning("SAMR : détail illisible %s (%s)", url, str(e)[:100])
                pos = body.find(title[-12:])
                yield {"url": url, "title": title, "date": d.group(0),
                       "body": body[pos:pos + 3000] if pos >= 0 else ""}
        log.info("SAMR : %d rappels lus sur la page", found)
        if not found:
            raise ValueError("SAMR : aucun rappel reconnu (la page a sans doute changé)")

    def normalize(self, raw: dict) -> dict:
        title, url = raw["title"], raw["url"]
        section = next((s for k, s in RUBRIQUES.items() if f"/{k}/" in url), None)
        sector = section or next((s for s, rx in MOTS if re.search(rx, title)), None) or classify_sector(title)
        text = title + " " + raw.get("body", "")
        risk, basis = "low", "Règle GPA v1 (chinois) : aucun terme de danger grave identifié → faible"
        for level, rx, fr in (("high", HIGH, "élevé"), ("medium", MEDIUM, "moyen")):
            m = rx.search(text)
            if m:
                risk, basis = level, f"Règle GPA v1 (chinois) : terme « {m.group(0)} » détecté → {fr}"
                break
        product = re.sub(r"^【[^】]*】", "", title).split("召回", 1)[-1].removeprefix("部分").removesuffix("的公告")
        return {
            "source_record_id": url,
            "title_original": title[:300],
            "product_name": product[:300] or None,
            "brand": None, "manufacturer": None, "model": None, "country_origin": None,
            "country_published": "CN",
            "publication_date": parse_date(raw["date"]).isoformat(),
            "sector": sector, "risk_level": risk, "risk_level_basis": basis,
            "hazard_original": None, "description_original": None,
            "measure_type": "recall", "measure_detail": None,
            "official_url": url, "image_url": None,
            "original_language": "zh",
            "raw_data": raw,
            "content_hash": content_hash(raw),
        }
