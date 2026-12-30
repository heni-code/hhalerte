"""Extrait la photo d'un PDF officiel et l'enregistre dans Supabase Storage (bucket public « recall-images »)."""
from __future__ import annotations
import io
import logging
import os
import requests

log = logging.getLogger("gpa.images")
BUCKET = "recall-images"


def largest_image(pdf: bytes) -> bytes | None:
    """Plus grande image des 3 premières pages, en JPEG (ignore logos et petites icônes)."""
    from pypdf import PdfReader
    best = None
    for page in PdfReader(io.BytesIO(pdf)).pages[:3]:
        for item in page.images:
            im = item.image
            if im.width >= 150 and im.height >= 150 and (best is None or im.width * im.height > best.width * best.height):
                best = im
    if best is None:
        return None
    best = best.convert("RGB")
    best.thumbnail((800, 800))
    out = io.BytesIO()
    best.save(out, "JPEG", quality=82)
    return out.getvalue()


def image_from_pdf(session, pdf_url: str, name: str) -> str | None:
    base, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not (base and key):
        return None
    try:
        r = session.get(pdf_url, timeout=90)
        r.raise_for_status()
        jpg = largest_image(r.content) if len(r.content) <= 15_000_000 else None
        if jpg is None:
            return None
        base = base.rstrip("/")
        up = requests.post(f"{base}/storage/v1/object/{BUCKET}/{name}.jpg", data=jpg, timeout=60, headers={
            "apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "image/jpeg", "x-upsert": "true"})
        if not up.ok:
            log.warning("Image non enregistrée (%s) : %s", up.status_code, up.text[:200])
            return None
        return f"{base}/storage/v1/object/public/{BUCKET}/{name}.jpg"
    except Exception as e:  # noqa: BLE001 — une image manquante ne bloque pas la collecte
        log.warning("Image illisible dans %s : %s", pdf_url, str(e)[:200])
        return None
