import csv
import json
from pathlib import Path

from .base import Connector


class ImportConnector(Connector):
    """Lit un CSV (UTF-8, séparateur , ou ;) ou un JSON (liste d'objets)."""

    def __init__(self, path):
        self.path = Path(path)

    def fetch(self, source):
        text = self.path.read_text(encoding="utf-8-sig")
        if self.path.suffix.lower() == ".json":
            return json.loads(text)
        header = text.split("\n", 1)[0]
        delimiter = ";" if header.count(";") > header.count(",") else ","
        return list(csv.DictReader(text.splitlines(keepends=True), delimiter=delimiter))
