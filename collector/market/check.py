"""Test de connexion : python -m market.check"""
from . import config, db


def main():
    config.check()
    for source in db.active_sources():
        print(source["id"], source["source_type"], source["name"])
    db.recent_listings(1)
    print("Connexion Supabase réussie, tables lisibles.")


if __name__ == "__main__":
    main()
