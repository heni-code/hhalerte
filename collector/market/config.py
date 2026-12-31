import os

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
# Clé secrète : côté serveur uniquement, jamais dans React
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
META_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_VERSION = os.getenv("META_GRAPH_VERSION", "")  # ex. vXX.0, selon votre application Meta
MAX_PAGES = int(os.getenv("MARKET_MAX_PAGES", "3"))
ACTIVE_CATEGORIES = os.getenv("MARKET_CATEGORIES", "TOY").split(",")
MIN_CONFIDENCE = 0.6
TIMEOUT = 30


def check():
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise SystemExit("Définissez SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY.")
