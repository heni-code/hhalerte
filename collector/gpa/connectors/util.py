"""Outils communs aux connecteurs."""
from __future__ import annotations
import html, re, unicodedata
from datetime import date

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d{1,2}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)")
_TAGS = re.compile(r"<[^>]+>")


def redact(text: str | None) -> str | None:
    """Retire adresses e-mail et numéros de téléphone (données personnelles éventuelles) du texte libre."""
    if not text:
        return text
    return _PHONE.sub("[numéro retiré]", _EMAIL.sub("[e-mail retiré]", text))


def strip_html(s: str | None) -> str | None:
    if not s:
        return None
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>", "\n", s)
    s = html.unescape(_TAGS.sub("", s))
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s).strip()
    return s or None


def akey(k: str) -> str:
    """Clé normalisée : minuscules, sans accents ni ponctuation (« Dernière mise à jour » -> dernieremiseajour)."""
    k = unicodedata.normalize("NFKD", k).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", k.lower())


def parse_date(s) -> date | None:
    m = re.match(r"\s*(\d{4})-?(\d{2})-?(\d{2})", str(s or ""))
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def trunc(s: str | None, n: int) -> str | None:
    if not s:
        return None
    s = s.strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def level_from_class(text: str | None) -> str | None:
    """« Class 1 », « Type II », « Class I » -> high / « 2 », « II » -> medium / « 3 », « III » -> low."""
    m = re.search(r"(?:class|type|classe)\s*(iii|ii|i|1|2|3)\b", (text or "").lower())
    if not m:
        return None
    return {"i": "high", "1": "high", "ii": "medium", "2": "medium", "iii": "low", "3": "low"}[m[1]]
