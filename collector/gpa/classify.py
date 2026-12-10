"""Classification indicative GPA : secteur + niveau de risque, par règles de mots-clés documentées.
Ce n'est PAS une évaluation officielle de l'autorité d'origine."""
from __future__ import annotations
import re

SECTORS = {
    "toys_childcare": "Jouets et articles de puériculture",
    "electrical_electronics": "Produits électriques et électroniques",
    "appliances": "Appareils électroménagers",
    "vehicles": "Véhicules et équipements automobiles",
    "machinery": "Machines et équipements industriels",
    "chemicals": "Produits chimiques",
    "cosmetics": "Produits cosmétiques et d'hygiène",
    "food": "Produits alimentaires",
    "supplements": "Compléments alimentaires",
    "medical_devices": "Dispositifs médicaux",
    "textiles": "Articles textiles et habillement",
    "furniture_household": "Meubles et articles ménagers",
    "ppe": "Équipements de protection individuelle",
    "sports_leisure": "Articles de sport et de loisirs",
    "other": "Autres produits",
}

# Ordre = priorité (la première catégorie qui correspond l'emporte).
SECTOR_RULES: list[tuple[str, list[str]]] = [
    ("toys_childcare", ["toy", "toys", "doll", "infant", "baby", "babies", "toddler", "child", "children", "kids", "crib",
                        "bassinet", "stroller", "high chair", "highchair", "pacifier", "teether", "playpen", "car seat",
                        "booster seat", "jouet", "bébé", "enfant"]),
    ("vehicles", ["vehicle", "car", "truck", "motorcycle", "tire", "tires", "automotive", "trailer", "atv", "utv",
                  "golf cart", "véhicule", "voiture"]),
    ("supplements", ["dietary supplement", "supplement", "vitamin", "complément alimentaire"]),
    ("medical_devices", ["medical device", "pacemaker", "catheter", "syringe", "wheelchair", "hearing aid", "glucose",
                         "dispositif médical"]),
    ("cosmetics", ["cosmetic", "shampoo", "lotion", "sunscreen", "makeup", "soap", "toothpaste", "deodorant", "nail",
                   "cosmétique"]),
    ("food", ["food", "snack", "candy", "beverage", "cereal", "meat", "cheese", "milk", "produce", "alimentaire"]),
    ("chemicals", ["chemical", "paint", "solvent", "adhesive", "cleaner", "bleach", "pesticide", "lighter fluid",
                   "chimique", "peinture"]),
    ("ppe", ["respirator", "safety glasses", "hard hat", "protective glove", "protective equipment", "face shield",
             "harness", "fall protection"]),
    ("appliances", ["appliance", "refrigerator", "freezer", "dishwasher", "oven", "microwave", "toaster", "air fryer",
                    "blender", "kettle", "coffee maker", "pressure cooker", "slow cooker", "washer", "dryer", "vacuum",
                    "space heater", "heater", "fan", "humidifier", "électroménager"]),
    ("electrical_electronics", ["battery", "batteries", "charger", "power bank", "cable", "cord", "extension cord",
                                "adapter", "lamp", "light", "led", "smartphone", "laptop", "tablet", "speaker", "tv",
                                "television", "electronic", "electrical", "e-bike", "ebike", "hoverboard", "outlet",
                                "électrique", "électronique"]),
    ("machinery", ["machine", "saw", "drill", "generator", "compressor", "forklift", "mower", "chainsaw", "power tool",
                   "industrial", "pump"]),
    ("textiles", ["clothing", "apparel", "jacket", "pajamas", "sleepwear", "hoodie", "shirt", "robe", "textile",
                  "drawstring", "vêtement"]),
    ("furniture_household", ["furniture", "chair", "table", "dresser", "bed", "mattress", "shelf", "bookcase", "sofa",
                             "couch", "candle", "cookware", "mug", "bottle", "meuble"]),
    ("sports_leisure", ["bicycle", "bike", "scooter", "skateboard", "helmet", "kayak", "paddle", "trampoline", "tent",
                        "grill", "fitness", "treadmill", "swim", "pool", "camping", "sport"]),
]

HIGH_TERMS = ["death", "died", "fatal", "fatality", "fire", "explosion", "explode", "electrocution", "choking",
              "strangulation", "suffocation", "asphyxiation", "drowning", "carbon monoxide", "poison", "amputation",
              "button battery", "magnet", "magnets", "serious injury", "serious injuries", "lead poisoning"]
MEDIUM_TERMS = ["burn", "burns", "shock", "laceration", "lacerations", "cut", "cuts", "fall", "falls", "tip-over",
                "tip over", "crush", "pinch", "entrapment", "injury", "injuries", "allergic", "undeclared",
                "fracture", "fractures", "skin", "impact", "hazard"]


def _compile(terms: list[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in terms) + r")\b", re.IGNORECASE)


_SECTOR_RE = [(slug, _compile(terms)) for slug, terms in SECTOR_RULES]
_HIGH_RE, _MEDIUM_RE = _compile(HIGH_TERMS), _compile(MEDIUM_TERMS)


def classify_sector(text: str) -> str:
    for slug, rx in _SECTOR_RE:
        if rx.search(text or ""):
            return slug
    return "other"


def assess_risk(text: str) -> tuple[str, str]:
    """Renvoie (niveau, justification). Indicatif, fondé sur les termes du danger décrit par la source."""
    m = _HIGH_RE.search(text or "")
    if m:
        return "high", f"Règle GPA v1 : terme « {m.group(0).lower()} » détecté dans le danger décrit → élevé"
    m = _MEDIUM_RE.search(text or "")
    if m:
        return "medium", f"Règle GPA v1 : terme « {m.group(0).lower()} » détecté dans le danger décrit → moyen"
    return "low", "Règle GPA v1 : aucun terme de danger grave identifié → faible"
