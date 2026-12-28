#!/usr/bin/env python3
"""Lee la web pública de cada clínica y guarda observaciones con fuente, fecha y confianza.
Uso: python scan.py clinics.csv   -> crea scan.db
Respeta robots.txt, espera entre peticiones y solo lee páginas públicas de la propia web.
"""
import csv, os, re, socket, sqlite3, ssl, statistics, sys, time, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urldefrag
import requests
from bs4 import BeautifulSoup

UA = "ClinicScan/0.2 (estudio de mejora; contacto: leadflow360@gmail.com)"
DELAY = float(os.environ.get("SCAN_DELAY", "2"))
MAX_PAGES = int(os.environ.get("SCAN_MAX_PAGES", "15"))
PRIORITY = re.compile(r"contact|cita|reserv|pide|solicit|urgenc|english|/en(/|$)", re.I)
SECONDARY = re.compile(r"tratamient|servicio|equipo|precio|financ|turismo|vacacion|blog", re.I)
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|zip|mp4|docx?|xlsx?)$", re.I)

TECH = {
    "wp-content": "WordPress", "wixstatic": "Wix", "squarespace": "Squarespace", "shopify": "Shopify",
    "googletagmanager": "Google Tag Manager", "google-analytics": "Google Analytics", "gtag(": "Google Analytics",
    "fbevents.js": "Meta Pixel", "doctoralia": "Doctoralia", "clinic cloud": "Clinic Cloud",
    "calendly": "Calendly", "hubspot": "HubSpot", "tidio": "Chat Tidio", "tawk.to": "Chat Tawk",
    "wa.me": "WhatsApp", "api.whatsapp": "WhatsApp", "whatsapp": "WhatsApp", "intercom": "Intercom",
    "recaptcha": "reCAPTCHA",
}
BOOKING_VENDORS = ("Doctoralia", "Clinic Cloud", "Calendly")
BOOKING = re.compile(r"(pide|reserva|solicita|pedir)[^<]{0,25}(cita|hora)|cita (previa|online)|reserva online|book (an )?appointment", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?34[\s.-]?)?([6789]\d{2}[\s.-]?\d{2,3}[\s.-]?\d{2,3}[\s.-]?\d{0,3})(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-zA-Z]{2,}")

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

db = sqlite3.connect("scan.db")
db.execute("DROP TABLE IF EXISTS obs")
db.execute("CREATE TABLE obs(clinic TEXT, kind TEXT, key TEXT, value TEXT, source_url TEXT, fetched_at TEXT, confidence TEXT)")

db.execute("DROP TABLE IF EXISTS pages")
db.execute("CREATE TABLE pages(clinic TEXT, ord INTEGER, url TEXT, status INTEGER, headers TEXT, html TEXT)")

def save(clinic, kind, key, value, url, conf="alta"):
    db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)", (clinic, kind, key, str(value)[:500], url, now(), conf))

def norm(u):
    u, _ = urldefrag(u)
    p = urlparse(u)
    return p._replace(path=p.path.rstrip("/") or "/", netloc=p.netloc.lower(), query="").geturl()

def digits(s):
    d = re.sub(r"\D", "", s)
    if d.startswith("0034"): d = d[4:]
    elif d.startswith("34") and len(d) == 11: d = d[2:]
    return d if len(d) == 9 else None

def ssl_days(host):
    try:
        with socket.create_connection((host, 443), timeout=10) as sock:
            with ssl.create_default_context().wrap_socket(sock, server_hostname=host) as t:
                exp = datetime.strptime(t.getpeercert()["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
        return (exp - datetime.now(timezone.utc)).days
    except Exception:
        return None

def sitemap_urls(s, base, host, limit=200):
    """URLs de la propia web listadas en sitemap.xml (y sitemaps hijos)."""
    out, todo = [], [urljoin(base, p) for p in ("/sitemap.xml", "/wp-sitemap.xml", "/sitemap_index.xml")]
    seen_maps = set()
    while todo and len(out) < limit and len(seen_maps) < 6:
        m = todo.pop(0)
        if m in seen_maps: continue
        seen_maps.add(m)
        try:
            r = s.get(m, timeout=15)
        except Exception:
            continue
        if r.status_code != 200 or "<loc" not in r.text: continue
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r.text):
            if loc.endswith(".xml"): todo.append(loc)
            elif urlparse(loc).netloc.lower() == host: out.append(norm(loc))
        time.sleep(DELAY)
    return out[:limit]

def probe_english(s, base, name):
    """Si no se vio inglés en los enlaces, comprueba directamente /en/ y /en."""
    for path in ("/en/", "/en"):
        try:
            r = s.get(urljoin(base, path), timeout=15)
        except Exception:
            continue
        final = urlparse(r.url).path.rstrip("/")
        if r.status_code == 200 and "html" in r.headers.get("Content-Type", "") and final.startswith("/en"):
            save(name, "observacion", "ingles", "la ruta /en/ existe", r.url, "media"); return True
        time.sleep(DELAY)
    return False

BLOCK_TITLE = re.compile(r"one moment|just a moment|attention required|checking your browser|verify you are human|access denied|are you a robot|captcha|un momento|verificando|acceso denegado", re.I)
def blocked_reason(r):
    if r.status_code in (401, 403, 429, 503): return f"el servidor responde HTTP {r.status_code}"
    head = r.text[:6000]
    m = re.search(r"<title[^>]*>(.*?)</title>", head, re.I | re.S)
    if m and BLOCK_TITLE.search(m.group(1)): return f"la web muestra una verificación anti-bots («{m.group(1).strip()[:50]}»)"
    if len(r.content) < 20000 and re.search(r"cf-chl|challenge-platform|_incapsula|captcha-delivery|px-captcha", head, re.I): return "la web muestra una verificación anti-bots"
    return None

def scan(name, base):
    if not base.startswith("http"): base = "https://" + base
    base = norm(base); host = urlparse(base).netloc
    rp = urllib.robotparser.RobotFileParser(urljoin(base, "/robots.txt"))
    try: rp.read()
    except Exception: pass
    s = requests.Session(); s.headers["User-Agent"] = UA
    save(name, "dato", "url_base", base, base)
    if not rp.can_fetch(UA, base):
        save(name, "dato", "lectura_bloqueada", "el robots.txt de la web no permite la lectura automática", base); return
    save(name, "dato", "https", base.startswith("https"), base)
    if base.startswith("https"):
        d = ssl_days(host)
        if d is not None: save(name, "dato", "ssl_dias_restantes", d, base)
    queue, seen, n, order = [(0, 0, base)], set(), 0, 0
    english_found = False
    for loc in sitemap_urls(s, base, host):
        if SKIP_EXT.search(urlparse(loc).path): continue
        order += 1
        queue.append((1 if PRIORITY.search(loc) else 2 if SECONDARY.search(loc) else 5, order, loc))
        if re.search(r"/en(/|$)", loc): english_found = True; save(name, "observacion", "ingles", "sitemap con rutas /en/", loc, "media")
    while queue and n < MAX_PAGES:
        queue.sort(); _, _, url = queue.pop(0)
        if url in seen or not rp.can_fetch(UA, url): continue
        seen.add(url)
        try:
            t0 = time.time(); r = s.get(url, timeout=20); dt = time.time() - t0
        except Exception as e:
            save(name, "error", "lectura", e, url); continue
        if "html" not in r.headers.get("Content-Type", "html"): continue
        bl = blocked_reason(r)
        if bl:
            if n == 0: save(name, "dato", "lectura_bloqueada", bl, url); break
            continue
        n += 1
        import json as _j
        db.execute("INSERT INTO pages VALUES (?,?,?,?,?,?)", (name, n, url, r.status_code, _j.dumps({k: v for k, v in r.headers.items()}), r.content.decode(r.encoding or "utf-8", "replace")[:600000]))
        save(name, "pagina", "leida", url, url)
        soup = BeautifulSoup(r.content, "html.parser"); low = str(soup).lower(); text = soup.get_text(" ")
        if n == 1:
            times = [dt]
            for _ in range(2):
                time.sleep(DELAY)
                try: t1 = time.time(); s.get(url, timeout=20); times.append(time.time() - t1)
                except Exception: pass
            save(name, "dato", "tiempo_carga_s", round(statistics.median(times), 2), url, "media")
            save(name, "dato", "mediciones_n", len(times), url)
            save(name, "dato", "servidor", r.headers.get("Server", "?"), url)
            t = soup.title.get_text(strip=True) if soup.title else ""
            d = soup.find("meta", attrs={"name": "description"})
            save(name, "dato", "title", t, url)
            save(name, "dato", "meta_description", d["content"].strip() if d and d.get("content") else "", url)
            save(name, "dato", "viewport_movil", bool(soup.find("meta", attrs={"name": "viewport"})), url, "media")
        for label in {l for sig, l in TECH.items() if sig in low}:
            save(name, "tecnologia", label, "detectada", url, "media")
        if BOOKING.search(str(soup)) or any(BOOKING.search(a.get_text(" ")) for a in soup.find_all(["a", "button"])):
            save(name, "observacion", "texto_reserva_cita", "si", url)
        if soup.find("form"): save(name, "observacion", "formulario", "si", url)
        nums = {digits(m) for m in PHONE.findall(text)} | {digits(a["href"][4:]) for a in soup.select('a[href^="tel:"]')}
        for p in sorted(x for x in nums if x): save(name, "contacto", "telefono", p, url)
        mails = set(EMAIL.findall(text)) | {a["href"][7:].split("?")[0] for a in soup.select('a[href^="mailto:"]')}
        for m in sorted(x.lower() for x in mails if not re.search(r"\.(png|jpe?g|webp|gif|svg)$", x, re.I)):
            save(name, "contacto", "email", m, url)
        ev = set()
        if (soup.html or {}).get("lang", "").lower().startswith("en"): ev.add("html lang=en")
        if "/en/" in url or url.endswith("/en"): ev.add("pagina en /en/")
        for l in soup.find_all(["a", "link"], attrs={"hreflang": True}):
            if l["hreflang"].lower().startswith("en"): ev.add("hreflang en")
        for a in soup.find_all("a", href=True):
            h, tx = a["href"].lower(), a.get_text(" ", strip=True).lower()
            if re.search(r"/en(/|$)|[?&]lang=en", h): ev.add("enlace /en/")
            if tx in ("english", "en", "inglés", "ingles"): ev.add("selector de idioma")
        for e in ev: save(name, "observacion", "ingles", e, url)
        if ev: english_found = True
        for a in soup.find_all("a", href=True):
            link = norm(urljoin(url, a["href"]))
            p = urlparse(link)
            if p.scheme not in ("http", "https") or p.netloc != host or SKIP_EXT.search(p.path) or link in seen: continue
            prio = 1 if PRIORITY.search(link) else 2 if SECONDARY.search(link) else 9
            if prio < 9: order += 1; queue.append((prio, order, link))
        time.sleep(DELAY)
    if not english_found: probe_english(s, base, name)
    save(name, "dato", "paginas_leidas", n, base)
    db.commit()

if __name__ == "__main__":
    for row in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
        if row.get("url", "").strip():
            print("→", row["name"]); scan(row["name"], row["url"].strip())
        else:
            print("sin url:", row["name"])
    print("Listo: scan.db")
