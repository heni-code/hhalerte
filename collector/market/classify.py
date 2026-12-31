import re

from . import config

KEYWORDS = {
    "TOY": ["jouet", "jouets", "peluche", "poupée", "lego", "playmobil", "puzzle", "toy", "toys",
            "jeu éducatif", "jeux éducatifs", "trottinette", "لعبة", "ألعاب", "العاب"],
    "COS": ["cosmétique", "maquillage", "parfum", "crème visage"],
    "ELE": ["électronique", "chargeur", "écouteurs", "électroménager"],
    "BABY": ["biberon", "poussette", "tétine", "couches bébé"],
    "HOME": ["vaisselle", "décoration", "rideau", "tapis"],
}


def classify(item):
    """Ajoute category_id et confidence, parmi les catégories actives uniquement."""
    text = f"{item['product_title']} {item['description']}".lower()
    scores = {
        cat: sum(bool(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text)) for w in KEYWORDS.get(cat, []))
        for cat in config.ACTIVE_CATEGORIES
    }
    best = max(scores, key=scores.get)
    hits = scores[best]
    item["category_id"] = best if hits else None
    item["confidence"] = 0.9 if hits > 1 else 0.7 if hits else 0.0
    return item
