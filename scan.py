#!/usr/bin/env python3
"""Recoge señales PÚBLICAS de la web de cada clínica y las guarda con fuente, fecha y confianza.
Uso: python scan.py clinics.csv   (rellena antes la columna url)
Respeta robots.txt, 1 petición cada 2 s, máx. 12 páginas por clínica.
"""
import csv, re, sqlite3, sys, time, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

UA = "ClinicScan/0.1 (estudio de mejora; contacto: leadflow360@gmail.com)"
DELAY, MAX_PAGES = 2.0, 12
KEY_PATHS = re.compile(r"contact|cita|reserv|pide|solicit|urgenc|tratamient|servicio|equipo|english|precio|financ|blog", re.I)

TECH = {  # firma en el HTML -> etiqueta
    "wp-content": "WordPress", "wixstatic": "Wix", "squarespace": "Squarespace", "shopify": "Shopify",
    "googletagmanager": "Google Tag Manager", "google-analytics": "Google Analytics", "gtag(": "Google Analytics",
    "fbevents.js": "Meta Pixel", "doctoralia": "Doctoralia (widget/enlace)", "clinic cloud": "Clinic Cloud",
    "calendly": "Calendly", "hubspot": "HubSpot", "tidio": "Tidio chat", "tawk.to": "Tawk chat",
    "whatsapp": "WhatsApp", "wa.me": "WhatsApp", "intercom": "Intercom", "recaptcha": "reCAPTCHA",
}
BOOKING = re.compile(r"(pide|reserva|solicita)[^<]{0,20}(cita|hora)|cita online|reserva online|book (an )?appointment", re.I)
PHONE = re.compile(r"(?:\+34\s?)?(?:[6789]\d{2}[\s.]?\d{3}[\s.]?\d{3}|9\d{2}[\s.]?\d{2}[\s.]?\d{2}[\s.]?\d{2})")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

db = sqlite3.connect("scan.db")
db.execute("""CREATE TABLE IF NOT EXISTS obs(clinic TEXT, kind TEXT, key TEXT, value TEXT,
              source_url TEXT, fetched_at TEXT, confidence TEXT)""")

def save(clinic, kind, key, value, url, conf="alta"):
    db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)",
               (clinic, kind, key, str(value)[:500], url, datetime.now(timezone.utc).isoformat(timespec="seconds"), conf))

def robots_for(base):
    rp = urllib.robotparser.RobotFileParser(urljoin(base, "/robots.txt"))
    try: rp.read()
    except Exception: pass
    return rp

def scan(name, base):
    if not base.startswith("http"): base = "https://" + base
    host = urlparse(base).netloc
    rp, s = robots_for(base), requests.Session()
    s.headers["User-Agent"] = UA
    queue, seen, n = [base], set(), 0
    save(name, "dato", "https", base.startswith("https"), base)
    while queue and n < MAX_PAGES:
        url = queue.pop(0)
        if url in seen or not rp.can_fetch(UA, url): continue
        seen.add(url); n += 1
        try:
            t0 = time.time(); r = s.get(url, timeout=15); dt = time.time() - t0
        except Exception as e:
            save(name, "error", "fetch", e, url, "alta"); continue
        if n == 1:
            save(name, "dato", "tiempo_carga_s", round(dt, 2), url, "media")
            save(name, "dato", "servidor", r.headers.get("Server", "?"), url)
        soup = BeautifulSoup(r.content, "html.parser"); html = str(soup)
        low = html.lower()
        for label in {l for sig, l in TECH.items() if sig in low}:
            save(name, "tecnologia", label, "detectada", url, "media")
        if BOOKING.search(html): save(name, "observacion", "texto_reserva_cita", "sí", url)
        if soup.find("form"): save(name, "observacion", "formulario", "sí", url)
        for t in {m.group().strip() for m in PHONE.finditer(soup.get_text(" "))}: save(name, "contacto", "telefono", t, url)
        for m in {m for m in EMAIL.findall(soup.get_text(" "))}: save(name, "contacto", "email_publicado", m, url)
        for a in soup.select("a[hreflang], link[hreflang]"): save(name, "observacion", "idioma_alternativo", a.get("hreflang"), url)
        if re.search(r"\benglish\b|/en/", low): save(name, "observacion", "menciona_ingles", "sí", url, "media")
        if n == 1:
            t = soup.title.string.strip() if soup.title and soup.title.string else ""
            d = soup.find("meta", attrs={"name": "description"})
            save(name, "dato", "title", t, url); save(name, "dato", "meta_description", d["content"] if d and d.get("content") else "falta", url)
            save(name, "dato", "viewport_movil", bool(soup.find("meta", attrs={"name": "viewport"})), url, "media")
        for a in soup.find_all("a", href=True):
            link = urljoin(url, a["href"]).split("#")[0]
            if urlparse(link).netloc == host and KEY_PATHS.search(link) and link not in seen: queue.append(link)
        time.sleep(DELAY)
    save(name, "dato", "paginas_revisadas", n, base)
    db.commit()

if __name__ == "__main__":
    for row in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
        if row["url"].strip():
            print("→", row["name"]); scan(row["name"], row["url"].strip())
        else:
            print("sin url:", row["name"])
    print("Listo. Datos en scan.db (tabla obs).")
