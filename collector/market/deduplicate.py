import re
from difflib import SequenceMatcher


def _clean(title):
    return " ".join(re.findall(r"\w+", (title or "").lower()))


def _same(a, b):
    if (a["source_id"], a["external_id"]) == (b["source_id"], b["external_id"]):
        return True
    if a["original_url"] == b["original_url"]:
        return True
    if a["price"] is None or b["price"] is None or float(a["price"]) != float(b["price"]):
        return False
    return SequenceMatcher(None, _clean(a["product_title"]), _clean(b["product_title"])).ratio() >= 0.92


def deduplicate(items, existing):
    seen, unique = list(existing), []
    for item in items:
        if not any(_same(item, other) for other in seen):
            unique.append(item)
            seen.append(item)
    return unique
