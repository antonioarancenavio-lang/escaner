#!/usr/bin/env python3
"""Busca clínicas nuevas en Google Maps (necesita GOOGLE_PLACES_KEY) y las deja en candidatas.csv
con el mismo formato que clinics.csv. Revisa el CSV y pasa las que quieras a clinics.csv.
Uso: python discover.py "clínica dental" "Murcia" [máx]
"""
import csv, os, sys
import requests
key = os.environ.get("GOOGLE_PLACES_KEY")
if not key: print("Falta GOOGLE_PLACES_KEY"); sys.exit(0)
q, ciudad = sys.argv[1], sys.argv[2]; mx = int(sys.argv[3]) if len(sys.argv) > 3 else 20
known = {r["url"].split("//")[-1].replace("www.", "").strip("/") for r in csv.DictReader(open("clinics.csv", encoding="utf-8"))}
F = "places.displayName,places.websiteUri,places.nationalPhoneNumber,places.regularOpeningHours.weekdayDescriptions,nextPageToken"
rows, tok = [], None
while len(rows) < mx:
    body = {"textQuery": f"{q} {ciudad}", "languageCode": "es", "pageSize": 20}
    if tok: body["pageToken"] = tok
    r = requests.post("https://places.googleapis.com/v1/places:searchText", json=body, timeout=30,
                      headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": F}); r.raise_for_status()
    j = r.json()
    for p in j.get("places", []):
        u = p.get("websiteUri", "")
        if not u or u.split("//")[-1].replace("www.", "").strip("/") in known: continue
        h = "; ".join((p.get("regularOpeningHours") or {}).get("weekdayDescriptions", []))
        rows.append({"name": p["displayName"]["text"], "url": u, "ciudad": ciudad, "pacientes_extranjeros": "", "fines_semana_cerrados": "",
                     "horario": h, "telefono_google": p.get("nationalPhoneNumber", ""), "notas": "candidata"})
    tok = j.get("nextPageToken")
    if not tok: break
cols = ["name", "url", "ciudad", "pacientes_extranjeros", "fines_semana_cerrados", "horario", "telefono_google", "notas"]
w = csv.DictWriter(open("candidatas.csv", "w", encoding="utf-8", newline=""), cols); w.writeheader(); w.writerows(rows[:mx])
print(len(rows[:mx]), "candidatas en candidatas.csv")
