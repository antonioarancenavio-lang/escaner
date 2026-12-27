#!/usr/bin/env python3
"""Opcional: si existe la variable GOOGLE_PLACES_KEY, trae de Google Maps horario, teléfono, dirección y web de cada clínica
(así no hay que escribirlos a mano en clinics.csv). Sin clave, no hace nada.
"""
import csv, os, sqlite3, sys
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests

key = os.environ.get("GOOGLE_PLACES_KEY")
if not key: print("Sin GOOGLE_PLACES_KEY: se usan los datos de clinics.csv"); sys.exit(0)
db = sqlite3.connect("scan.db")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def save(clinic, k, v, conf="alta"):
    db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)", (clinic, "google", k, str(v)[:500], "Google Maps (Places API)", now(), conf))

FIELDS = "places.displayName,places.formattedAddress,places.nationalPhoneNumber,places.websiteUri,places.regularOpeningHours.weekdayDescriptions,places.rating,places.userRatingCount,places.reviews.publishTime,places.reviews.rating"
for row in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    name, city = row["name"], row.get("ciudad", "")
    try:
        r = requests.post("https://places.googleapis.com/v1/places:searchText", timeout=30,
                          headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS},
                          json={"textQuery": f"{name} {city}", "languageCode": "es", "maxResultCount": 1})
        r.raise_for_status()
        p = (r.json().get("places") or [None])[0]
        if not p: save(name, "sin_resultado", "no se encontró la ficha", "baja"); continue
        site = urlparse(p.get("websiteUri", "")).netloc.replace("www.", "")
        mine = urlparse(row["url"]).netloc.replace("www.", "")
        ok = bool(site) and (site == mine)
        save(name, "coincide_web", "si" if ok else "no", "alta" if ok else "baja")
        if p.get("nationalPhoneNumber"): save(name, "telefono", p["nationalPhoneNumber"])
        if p.get("formattedAddress"): save(name, "direccion", p["formattedAddress"])
        if p.get("rating") is not None: save(name, "rating", p["rating"])
        if p.get("userRatingCount") is not None: save(name, "resenas_n", p["userRatingCount"])
        times = sorted((x.get("publishTime") for x in p.get("reviews", []) if x.get("publishTime")), reverse=True)
        if times:
            dias = (datetime.now(timezone.utc) - datetime.fromisoformat(times[0].replace("Z", "+00:00"))).days
            save(name, "ultima_resena_dias", dias, "media")
        hrs = p.get("regularOpeningHours", {}).get("weekdayDescriptions")
        if hrs: save(name, "horario", "; ".join(hrs))
    except Exception as e:
        save(name, "error", e, "baja")
    db.commit()
print("Listo: Google Maps")
