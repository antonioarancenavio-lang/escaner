#!/usr/bin/env python3
"""Búsqueda automática de clínicas y sus URLs.
Fuentes: OpenStreetMap (gratis, sin clave) y, si hay GOOGLE_PLACES_KEY, Google Maps.
Cada URL se verifica (abre, sin bucles de redirección, título coherente con el nombre).
Uso:
  python discover.py Murcia [máx] [sector] [--add]   sector: dentista|fisioterapeuta|veterinario|optica|psicologo|abogado|peluqueria     busca dentistas y escribe candidatas.csv (con --add las añade a clinics.csv)
  python discover.py --verify                 comprueba las URLs de clinics.csv
"""
import csv, os, re, sys, unicodedata
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "ClinicScan/0.2 (estudio de mejora; contacto: leadflow360@gmail.com)"}
COLS = ["name", "url", "ciudad", "pacientes_extranjeros", "fines_semana_cerrados", "horario", "telefono_google", "notas", "sector"]
def norm(s): return re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode())
def host(u): return re.sub(r"^www\.", "", u.split("//")[-1].split("/")[0].lower())
STOP = {"clinica", "dental", "dentista", "dentistas", "clinic", "murcia", "de", "la", "el", "y", "centro", "odontologia", "del", "los", "las"}

def verify(name, url):
    """Devuelve (url_final, estado). estado: ok / revisar: ... / error: ..."""
    try:
        r = requests.get(url, headers=UA, timeout=20, allow_redirects=True)
        if r.status_code >= 400: return url, f"error: HTTP {r.status_code}"
        soup = BeautifulSoup(r.content, "html.parser")
        txt = norm((soup.title.string if soup.title and soup.title.string else "") + " " + " ".join(h.get_text(" ") for h in soup.find_all(["h1", "h2"])[:4]) + " " + host(r.url))
        toks = [t for t in norm(name).split() if t not in STOP and len(t) > 2]
        ok = not toks or any(t in txt for t in toks)
        return r.url, "ok" if ok else "revisar: el título no menciona el nombre (¿es la web correcta?)"
    except requests.exceptions.TooManyRedirects: return url, "error: bucle de redirecciones"
    except Exception as e: return url, f"error: {type(e).__name__}"

SECTOR_OSM = {"dentista": ['"amenity"="dentist"', '"healthcare"="dentist"'], "fisioterapeuta": ['"healthcare"="physiotherapist"'],
              "veterinario": ['"amenity"="veterinary"'], "optica": ['"shop"="optician"'], "psicologo": ['"healthcare"="psychotherapist"'],
              "abogado": ['"office"="lawyer"'], "peluqueria": ['"shop"="hairdresser"']}
SECTOR_Q = {"dentista": "clínica dental", "fisioterapeuta": "clínica de fisioterapia", "veterinario": "clínica veterinaria", "optica": "óptica",
            "psicologo": "psicólogo", "abogado": "despacho de abogados", "peluqueria": "peluquería"}
SECTOR = "dentista"

def osm(city, mx):
    parts = "".join(f"nwr[{t}](area.a);" for t in SECTOR_OSM[SECTOR])
    q = f'[out:json][timeout:60];area[name="{city}"]["boundary"="administrative"]->.a;({parts});out tags center {mx * 6};'
    r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, headers=UA, timeout=90); r.raise_for_status()
    out = []
    for e in r.json().get("elements", []):
        t = e.get("tags", {}); u = t.get("website") or t.get("contact:website")
        if t.get("name") and u:
            if not u.startswith("http"): u = "https://" + u
            out.append({"name": t["name"], "url": u, "telefono_google": t.get("phone") or t.get("contact:phone", ""), "horario": t.get("opening_hours", ""), "src": "OpenStreetMap"})
    return out

def google(city, mx):
    key = os.environ.get("GOOGLE_PLACES_KEY")
    if not key: return []
    F = "places.displayName,places.websiteUri,places.nationalPhoneNumber,places.regularOpeningHours.weekdayDescriptions,nextPageToken"
    out, tok = [], None
    while len(out) < mx * 3:
        body = {"textQuery": f"{SECTOR_Q[SECTOR]} {city}", "languageCode": "es", "pageSize": 20}
        if tok: body["pageToken"] = tok
        r = requests.post("https://places.googleapis.com/v1/places:searchText", json=body, timeout=30, headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": F}); r.raise_for_status()
        j = r.json()
        for p in j.get("places", []):
            if p.get("websiteUri"):
                out.append({"name": p["displayName"]["text"], "url": p["websiteUri"], "telefono_google": p.get("nationalPhoneNumber", ""),
                            "horario": "; ".join((p.get("regularOpeningHours") or {}).get("weekdayDescriptions", [])), "src": "Google Maps"})
        tok = j.get("nextPageToken")
        if not tok: break
    return out

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if "--verify" in sys.argv:
        for r in csv.DictReader(open("clinics.csv", encoding="utf-8")):
            u, st = verify(r["name"], r["url"]); print(f"{st:60} {r['name']}  {u}")
        return
    global SECTOR
    city = a[0] if a else "Murcia"; mx = int(a[1]) if len(a) > 1 else 20
    SECTOR = a[2] if len(a) > 2 and a[2] in SECTOR_OSM else "dentista"
    known = {host(r["url"]) for r in csv.DictReader(open("clinics.csv", encoding="utf-8"))}
    found, seen = [], set(known)
    for fn in (google, osm):
        try: items = fn(city, mx)
        except Exception as e: print(f"{fn.__name__}: {type(e).__name__}: {e}"); continue
        for c in items:
            h = host(c["url"])
            if h in seen or any(x in h for x in ("facebook.com", "instagram.com", "doctoralia", "topdoctors", "google.com")): continue
            seen.add(h); found.append(c)
    rows = []
    for c in found:
        if len(rows) >= mx: break
        u, st = verify(c["name"], c["url"])
        if st.startswith("error"): print("descartada:", c["name"], st); continue
        rows.append({"name": c["name"], "url": u, "ciudad": city, "pacientes_extranjeros": "", "fines_semana_cerrados": "", "horario": c["horario"],
                     "telefono_google": c["telefono_google"], "notas": f"candidata ({c['src']}); verificación: {st}", "sector": SECTOR})
    w = csv.DictWriter(open("candidatas.csv", "w", encoding="utf-8", newline=""), COLS); w.writeheader(); w.writerows(rows)
    print(len(rows), "candidatas en candidatas.csv")
    if "--add" in sys.argv and rows:
        good = [r for r in rows if r["notas"].endswith("ok")]
        with open("clinics.csv", "a", encoding="utf-8", newline="") as f: csv.DictWriter(f, COLS).writerows(good)
        print(len(good), "añadidas a clinics.csv (las 'revisar' se quedan solo en candidatas.csv)")

if __name__ == "__main__": main()
