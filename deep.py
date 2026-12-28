#!/usr/bin/env python3
"""Análisis profundo sin más peticiones a las páginas ya leídas: reutiliza el HTML guardado por scan.py.
Hace solo unas pocas comprobaciones extra (enlaces internos, robots/sitemap, DNS de correo) con pausa y respetando robots.txt.
Guarda kind='deep' en scan.db. Uso: python deep.py clinics.csv   (después de scan.py)
"""
import csv, json, os, re, sqlite3, sys, time, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urldefrag
import requests
from bs4 import BeautifulSoup

UA = "ClinicScan/0.2 (estudio de mejora; contacto: leadflow360@gmail.com)"
DELAY = float(os.environ.get("SCAN_DELAY", "2"))
db = sqlite3.connect("scan.db")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
db.execute("DELETE FROM obs WHERE kind='deep'")
def save(c, key, val, url, conf="alta"): db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)", (c, "deep", key, str(val)[:600], url, now(), conf))

SERV = {"dentista": {"Implantes": r"implant", "Ortodoncia": r"ortodonc|brackets", "Ortodoncia invisible": r"invisalign|alineadores|ortodoncia invisible",
        "Blanqueamiento": r"blanquea", "Endodoncia": r"endodonc", "Periodoncia": r"periodonc|\benc[ií]as", "Odontopediatría": r"odontopediatr|dentista infantil|ni[ñn]os",
        "Estética dental": r"carillas|est[ée]tica dental", "Prótesis": r"pr[óo]tesis|coronas", "Cirugía oral": r"cirug[ií]a", "Urgencias": r"urgenc", "Bruxismo y ATM": r"bruxism|f[ée]rula|\batm\b"}}
TRUST = {"equipo": r"nuestro equipo|equipo (m[ée]dico|profesional|de profesionales)|conoce(nos)? al equipo", "colegiado": r"colegiad|n[ºo°]\.? ?col",
         "precios": r"€|euros|presupuesto (gratuito|sin compromiso)|tarifas|precios", "financiacion": r"financia", "opiniones": r"opiniones|testimonios|rese[ñn]as|valoraciones de (nuestros )?pacientes",
         "faq": r"preguntas frecuentes|\bfaq\b", "primera_visita": r"primera (visita|consulta)|revisi[óo]n gratuita|estudio gratuito|valoraci[óo]n gratuita",
         "aseguradoras": r"sanitas|adeslas|asisa|dkv|mapfre|aseguradora|seguros? m[ée]dicos?", "antes_despues": r"antes y despu[ée]s|casos cl[ée]nicos"}
SOCIAL = {"instagram.com": "Instagram", "facebook.com": "Facebook", "tiktok.com": "TikTok", "youtube.com": "YouTube", "linkedin.com": "LinkedIn", "google.com/maps": "Google Maps", "maps.app.goo.gl": "Google Maps"}
SEC_HDR = {"strict-transport-security": "HSTS", "x-content-type-options": "X-Content-Type-Options", "content-security-policy": "CSP", "x-frame-options": "X-Frame-Options", "referrer-policy": "Referrer-Policy"}

def analyse(name, sector):
    rows = db.execute("SELECT ord,url,status,headers,html FROM pages WHERE clinic=? ORDER BY ord", (name,)).fetchall()
    if not rows: return
    host = urlparse(rows[0][1]).netloc; home = rows[0][1]
    soups = [(u, BeautifulSoup(h, "html.parser"), json.loads(hd or "{}")) for _, u, st, hd, h in rows]
    save(name, "paginas_analizadas", len(soups), home)
    texts = {u: re.sub(r"\s+", " ", s.get_text(" ")).lower() for u, s, _ in soups}
    allt = " ".join(texts.values())
    hu, hs, hh = soups[0]
    # cabeceras de seguridad (portada)
    low = {k.lower(): v for k, v in hh.items()}
    present = [v for k, v in SEC_HDR.items() if k in low]
    save(name, "cabeceras_seguridad", ", ".join(present) or "ninguna", home); save(name, "cabeceras_n", len(present), home)
    if re.search(r"\d+\.\d+", low.get("server", "")) or low.get("x-powered-by"): save(name, "servidor_expone_version", f"{low.get('server','')} {low.get('x-powered-by','')}".strip(), home, "media")
    gen = hs.find("meta", attrs={"name": "generator"})
    if gen and gen.get("content"): save(name, "generador", gen["content"], home)
    # SEO y estructura
    h1s = len(hs.find_all("h1")); save(name, "h1_portada", h1s, home)
    save(name, "canonical", "si" if hs.find("link", rel="canonical") else "no", home)
    save(name, "open_graph", "si" if hs.find("meta", property="og:title") and hs.find("meta", property="og:image") else "no", home)
    imgs = hs.find_all("img"); noalt = [i for i in imgs if not (i.get("alt") or "").strip()]
    save(name, "imagenes_portada", len(imgs), home); save(name, "imagenes_sin_alt", len(noalt), home)
    save(name, "palabras_portada", len(texts[hu].split()), home)
    noindex = [u for u, s, _ in soups if (m := s.find("meta", attrs={"name": "robots"})) and "noindex" in (m.get("content") or "").lower()]
    for u in noindex: save(name, "noindex", "si", u)
    titles = [(s.title.get_text(strip=True) if s.title else "") for _, s, _ in soups]
    dup = len(titles) - len(set(t for t in titles if t)); save(name, "titulos_repetidos", dup, home, "media")
    nodesc = sum(1 for _, s, _ in soups if not (s.find("meta", attrs={"name": "description"}) or {}).get("content")); save(name, "paginas_sin_descripcion", nodesc, home)
    # datos estructurados
    types, props = set(), set()
    for _, s, _ in soups:
        for sc in s.find_all("script", type="application/ld+json"):
            try: data = json.loads(sc.string or "")
            except Exception: continue
            for node in (data if isinstance(data, list) else data.get("@graph", [data])):
                if isinstance(node, dict):
                    t = node.get("@type"); types |= set(t if isinstance(t, list) else [t]) if t else set()
                    props |= {k for k in ("address", "telephone", "openingHours", "openingHoursSpecification", "aggregateRating", "geo", "medicalSpecialty") if k in node}
    save(name, "schema_tipos", ", ".join(sorted(str(t) for t in types)) or "ninguno", home); save(name, "schema_propiedades", ", ".join(sorted(props)) or "ninguna", home)
    # idioma / copyright
    yrs = [int(y) for y in re.findall(r"(?:©|copyright|&copy;)\s*(?:\d{4}\s*[-–]\s*)?(20\d\d)", " ".join(str(s) for _, s, _ in soups), re.I)]
    if yrs: save(name, "copyright_anio", max(yrs), home, "media")
    # servicios
    for lab, rx in SERV.get(sector, {}).items():
        hit = next((u for u, t in texts.items() if re.search(rx, t)), None)
        link = next((u for u, s, _ in soups if any(re.search(rx, (a.get("href", "") + " " + a.get_text(" ")).lower()) for a in s.find_all("a"))), None)
        if hit or link: save(name, "servicio", lab, link or hit, "media")
    # confianza y legal
    for k, rx in TRUST.items():
        hit = next((u for u, t in texts.items() if re.search(rx, t)), None)
        if hit: save(name, f"confianza_{k}", "si", hit)
    for k, rx in {"aviso_legal": r"aviso legal", "privacidad": r"pol[ií]tica de privacidad|privacidad", "cookies": r"pol[ií]tica de cookies|cookies"}.items():
        hit = next((u for u, s, _ in soups if any(re.search(rx, a.get_text(" ").lower() + " " + a.get("href", "").lower()) for a in s.find_all("a"))), None)
        if hit: save(name, f"legal_{k}", "si", hit)
    # formularios
    for u, s, _ in soups:
        for i, f in enumerate(s.find_all("form")):
            ctrl = [x for x in f.find_all(["input", "textarea", "select"]) if x.get("type") not in ("hidden", "submit", "button", "image")]
            if len(ctrl) < 2 or f.find("input", attrs={"type": "search"}) or "search" in (f.get("role") or "") or re.search(r"buscar|search|newsletter|suscri", f.get_text(" ").lower() + str(f.get("class", ""))): continue
            chk = [x for x in ctrl if x.get("type") == "checkbox"]
            ctrl = list({(x.get("name") or id(x)): x for x in ctrl}.values())
            save(name, "form_campos", len(ctrl), u); save(name, "form_obligatorios", sum(1 for x in ctrl if x.has_attr("required")), u, "media")
            save(name, "form_consentimiento", "si" if any(re.search(r"privacidad|acepto|protecci[óo]n de datos", (c.parent.get_text(" ") if c.parent else "").lower()) for c in chk) else "no", u, "media")
            save(name, "form_captcha", "si" if "recaptcha" in str(f).lower() or "hcaptcha" in str(f).lower() or "turnstile" in str(f).lower() else "no", u, "media")
    # redes y correo
    soc = set()
    for _, s, _ in soups:
        for a in s.find_all("a", href=True):
            for dom, lab in SOCIAL.items():
                if dom in a["href"]: soc.add(lab)
        for f in s.find_all("iframe", src=True):
            if "google.com/maps" in f["src"]: soc.add("Google Maps")
    if soc: save(name, "redes", ", ".join(sorted(soc)), home)
    mixed = [u for u, s, _ in soups if u.startswith("https") and any(str(t.get("src") or t.get("href") or "").startswith("http://") for t in s.find_all(["img", "script", "link", "iframe"]))]
    for u in mixed[:3]: save(name, "contenido_mixto", "si", u, "media")
    # profundidad: ¿se llega a un formulario/cita desde la portada en 1 clic?
    form_urls = {u for u, s, _ in soups if s.find("form")} | {u for u, t in texts.items() if re.search(r"pide tu cita|solicita cita|reserva tu cita", t)}
    hl = {re.sub(r"/$", "", urldefrag(urljoin(home, a["href"]))[0]) for a in hs.find_all("a", href=True)}
    save(name, "cita_a_un_clic", "si" if (hu in form_urls or any(re.sub(r"/$", "", u) in hl for u in form_urls)) else "no", home, "media")
    # enlaces rotos (internos, máx. 25)
    rp = urllib.robotparser.RobotFileParser(urljoin(home, "/robots.txt"))
    try: rp.read()
    except Exception: rp = None
    srcmap = {}
    for u, s, _ in soups:
        for a in s.find_all("a", href=True):
            l = urldefrag(urljoin(u, a["href"]))[0]
            p = urlparse(l)
            if p.scheme in ("http", "https") and p.netloc == host and not re.search(r"\.(pdf|jpe?g|png|webp|zip)$", p.path, re.I): srcmap.setdefault(l, u)
    sess = requests.Session(); sess.headers["User-Agent"] = UA
    seen_ok = {u for u, *_ in soups}; checked = 0; broken = 0
    for l, src in list(srcmap.items()):
        if l in seen_ok or checked >= 25 or (rp and not rp.can_fetch(UA, l)): continue
        checked += 1; time.sleep(DELAY / 2)
        try:
            st = sess.head(l, timeout=15, allow_redirects=True).status_code
            if st in (403, 405) or st >= 400: st = sess.get(l, timeout=15, allow_redirects=True).status_code
            if st in (404, 410): time.sleep(DELAY); st = sess.get(l, timeout=15, allow_redirects=True).status_code
            if st in (404, 410): save(name, "enlace_roto", f"{st} {l}", src); broken += 1
        except requests.exceptions.TooManyRedirects: save(name, "enlace_roto", f"bucle de redirecciones {l}", src); broken += 1
        except Exception: pass
    save(name, "enlaces_comprobados", checked, home); save(name, "enlaces_rotos_n", broken, home)
    # robots / sitemap
    try:
        r = sess.get(urljoin(home, "/robots.txt"), timeout=15)
        if r.status_code == 200 and re.search(r"(?im)^\s*disallow:\s*/\s*$", r.text) and re.search(r"(?im)^user-agent:\s*\*", r.text): save(name, "robots_bloquea_todo", "si", urljoin(home, "/robots.txt"), "media")
        save(name, "robots_txt", "si" if r.status_code == 200 else "no", urljoin(home, "/robots.txt"))
        save(name, "sitemap_en_robots", "si" if "sitemap:" in r.text.lower() else "no", urljoin(home, "/robots.txt"), "media")
    except Exception: pass
    # correo: dominio propio y SPF/DMARC
    mails = {v for (v,) in db.execute("SELECT value FROM obs WHERE clinic=? AND kind='contacto' AND key='email'", (name,))}
    gen_m = [m for m in mails if re.search(r"@(gmail|hotmail|outlook|yahoo|icloud)\.", m)]
    if gen_m: save(name, "correo_generico", ", ".join(sorted(gen_m)), home)
    dom = host.replace("www.", "")
    try:
        import dns.resolver
        txt = lambda d: " ".join(b.decode() if isinstance(b, bytes) else b for r in dns.resolver.resolve(d, "TXT", lifetime=8) for b in r.strings)
        try: save(name, "spf", "si" if "v=spf1" in txt(dom) else "no", dom, "media")
        except Exception: save(name, "spf", "no", dom, "baja")
        try: save(name, "dmarc", "si" if "v=dmarc1" in txt("_dmarc." + dom).lower() else "no", dom, "media")
        except Exception: save(name, "dmarc", "no", dom, "baja")
    except ImportError: pass

if __name__ == "__main__":
    for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
        if r.get("url", "").strip():
            print("→ deep", r["name"]); analyse(r["name"], (r.get("sector") or "dentista").strip())
    db.commit(); print("Listo: deep")
