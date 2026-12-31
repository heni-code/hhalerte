import hashlib
import re
from datetime import datetime, timezone

GOVERNORATES = {
    "Ariana": "أريانة", "Béja": "باجة", "Ben Arous": "بن عروس", "Bizerte": "بنزرت",
    "Gabès": "قابس", "Gafsa": "قفصة", "Jendouba": "جندوبة", "Kairouan": "القيروان",
    "Kasserine": "القصرين", "Kébili": "قبلي", "Le Kef": "الكاف", "Mahdia": "المهدية",
    "Manouba": "منوبة", "Médenine": "مدنين", "Monastir": "المنستير", "Nabeul": "نابل",
    "Sfax": "صفاقس", "Sidi Bouzid": "سيدي بوزيد", "Siliana": "سليانة", "Sousse": "سوسة",
    "Tataouine": "تطاوين", "Tozeur": "توزر", "Tunis": "تونس العاصمة", "Zaghouan": "زغوان",
}
BRANDS = ["Lego", "Playmobil", "Barbie", "Hot Wheels", "Fisher-Price", "Chicco", "VTech", "Mattel"]

NUMBER = r"(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)([.,]\d{1,3})?"
PRICE = re.compile(NUMBER + r"\s*(?:dt|tnd|dinars?|د\.ت|دينار)(?!\w)", re.I)
PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?:(?:\+|00)216[ .-]?)?\b\d{2}[ .-]?\d{3}[ .-]?\d{3}\b")


def parse_price(text):
    """Ne retient un montant que s'il est suivi d'une devise. 45,500 DT = 45.5."""
    m = PRICE.search(text or "")
    if not m:
        return None
    whole = re.sub(r"\s", "", m.group(1))
    return float(whole + (m.group(2) or "").replace(",", "."))


def _find(name, text):
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I)


def normalize(raw, source):
    text = PERSONAL.sub("[masqué]", (raw.get("description") or "").strip())
    title = PERSONAL.sub("[masqué]", (raw.get("title") or "").strip())
    if not title:
        title = text.split("\n")[0]
    url = (raw.get("url") or "").strip()
    price = raw.get("price")
    if price in (None, ""):
        price = parse_price(f"{title}\n{text}")
    else:
        try:
            price = float(str(price).replace(" ", "").replace(",", "."))
        except ValueError:
            price = None
    full = f"{title} {text}"
    gov = next((g for g, ar in GOVERNORATES.items() if _find(g, full) or ar in full), None)
    return {
        "source_id": source["id"],
        "external_id": str(raw.get("external_id") or hashlib.sha256((url or full).encode()).hexdigest()[:32]),
        "source_type": source["source_type"],
        "product_title": title[:200],
        "description": text[:5000],
        "brand": next((b for b in BRANDS if _find(b, full)), None),
        "price": price,
        "currency": raw.get("currency") or "TND",
        "governorate": raw.get("governorate") or gov,
        "published_at": raw.get("published_at") or None,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "original_url": url,
        "image_url": raw.get("image_url") or None,
        "review_status": "pending",
    }
