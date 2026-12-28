#!/usr/bin/env python3
"""Genera un informe HTML por clínica a partir de scan.db (+ render/psi/google) y clinics.csv.
Todo son reglas fijas: cada hallazgo lleva fuente y confianza, y lo no detectado se marca como tal.
Uso: python report.py clinics.csv "Tu nombre"
"""
import json, base64, csv, html, os, re, sqlite3, statistics, sys
from collections import defaultdict
from datetime import datetime

AUTOR = sys.argv[2] if len(sys.argv) > 2 else ""
FREEMAIL = ("yahoo.", "gmail.", "hotmail.", "outlook.", "icloud.", "live.")
E = html.escape

def es(x, nd=2): return f"{x:.{nd}f}".replace(".", ",")
SECTORES = {  # clave: (regex del título, texto para el aviso, nombre plural para la comparativa)
    "dentista": (r"dentist|dental|odontolog", "«dentista/clínica dental»", "clínicas dentales"),
    "fisioterapeuta": (r"fisio", "«fisioterapia»", "clínicas de fisioterapia"),
    "veterinario": (r"veterinar", "«veterinario»", "clínicas veterinarias"),
    "optica": (r"óptic|optic", "«óptica»", "ópticas"),
    "psicologo": (r"psic", "«psicólogo»", "centros de psicología"),
    "abogado": (r"abog|bufete|despacho", "«abogados»", "despachos de abogados"),
    "peluqueria": (r"peluquer|barber", "«peluquería»", "peluquerías"),
}
def sec(meta): return SECTORES.get((meta or {}).get("sector") or "dentista", SECTORES["dentista"])
def pl(n,a,b): return f"{n} {a if n==1 else b}"
def pg(n): return f"{n} página" + ("" if n == 1 else "s")
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def slug(s): return re.sub(r"[^a-z0-9]+", "-", __import__("unicodedata").normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()).strip("-")
def fmt_phone(d):
    d = re.sub(r"\D", "", d)[-9:]
    return f"{d[:3]} {d[3:6]} {d[6:]}" if d[:1] in "67" else f"{d[:3]} {d[3:5]} {d[5:7]} {d[7:]}"

# ------------------------------------------------------------------ datos
def load(path="scan.db"):
    data = defaultdict(list)
    for c, k, key, v, u, conf, ts in sqlite3.connect(path).execute(
            "SELECT clinic,kind,key,value,source_url,confidence,fetched_at FROM obs"):
        data[c].append((k, key, v, u, conf, ts))
    return data

def facts(rows):
    f = {"pages": sorted({u for k, key, v, u, c, t in rows if k == "pagina"})}
    one = lambda kind, key: next((v for k, kk, v, u, c, t in rows if k == kind and kk == key), None)
    pages = lambda kind, key: {u for k, kk, v, u, c, t in rows if k == kind and kk == key}
    f["base"] = one("dato", "url_base") or ""
    f["speed"] = num(one("dato", "tiempo_carga_s"))
    f["https"] = one("dato", "https") == "True"
    f["viewport"] = one("dato", "viewport_movil") == "True"
    f["ssl_days"] = num(one("dato", "ssl_dias_restantes"))
    f["title"], f["desc"] = one("dato", "title") or "", one("dato", "meta_description") or ""
    f["forms"], f["booking"] = pages("observacion", "formulario"), pages("observacion", "texto_reserva_cita")
    f["english"] = sorted({v for k, kk, v, u, c, t in rows if k == "observacion" and kk == "ingles"})
    tech = defaultdict(set)
    for k, kk, v, u, c, t in rows:
        if k == "tecnologia": tech[kk].add(u)
    f["tech"] = tech
    ph, em = defaultdict(set), defaultdict(set)
    for k, kk, v, u, c, t in rows:
        if k == "contacto" and kk == "telefono": ph[v].add(u)
        if k == "contacto" and kk == "email": em[v].add(u)
    f["phones"], f["emails"] = ph, em
    f["errors"] = [(v, u) for k, kk, v, u, c, t in rows if k == "error"]
    f["contact_read"] = any(re.search(r"contact|cita|reserv", u, re.I) for u in f["pages"])
    f["date"] = min((t for *_, t in rows), default="")[:10]
    for kind in ("render", "psi", "google"):
        d = {}
        for k, kk, v, u, c, t in rows:
            if k == kind: d.setdefault(kk, []).append(v)
        f[kind] = d
    return f

def r1(f, key, kind="render"):
    v = f[kind].get(key); return v[0] if v else None
def rmax(f, key):
    vals = [num(x) for x in f["render"].get(key, []) if num(x) is not None]; return max(vals) if vals else 0
def rset(f, key):
    out = set()
    for v in f["render"].get(key, []):
        out |= {x.strip() for x in v.split(",") if x.strip()}
    return out

def derived(f, meta):
    d = {}
    t = f["tech"]
    d["booking_vendors"] = rset(f, "widget_reserva") | {v for v in ("Doctoralia", "Clinic Cloud", "Calendly") if v in t}
    d["chat"] = rset(f, "widget_chat") | {v for v in t if v.startswith("Chat ") or v in ("Intercom", "HubSpot")}
    d["whatsapp"] = "WhatsApp" in t or rmax(f, "enlaces_whatsapp") > 0
    d["english"] = bool(f["english"]) or r1(f, "idioma_en") == "si"
    d["has_form"] = bool(f["forms"]) or rmax(f, "formularios_visibles") > 0
    d["has_cta"] = bool(f["booking"]) or rmax(f, "boton_cita") > 0
    d["booking_path"] = d["has_form"] or d["has_cta"] or bool(d["booking_vendors"])
    d["load"] = num(r1(f, "carga_s_mediana")) or f["speed"]
    d["render_ok"] = r1(f, "peticiones") is not None
    d["psi_ok"] = num(r1(f, "performance", "psi")) is not None
    g = f["google"]
    d["g_phone"] = (g.get("telefono") or [meta.get("telefono_google")])[0]
    d["g_hours"] = (g.get("horario") or [meta.get("horario")])[0]
    d["g_addr"] = (g.get("direccion") or [""])[0]
    return d

def conf_absent(f, d):
    return "Media" if (len(f["pages"]) >= 6 and f["contact_read"]) or d["render_ok"] else "Baja"

# ------------------------------------------------------------------ puntuación
def score(f, d, meta):
    ext = (meta.get("pacientes_extranjeros") or "").lower() == "si"
    ciudad = (meta.get("ciudad") or "").lower()
    t, tl = f["tech"], f["title"].lower()
    A = []
    perf = num(r1(f, "performance", "psi"))
    A.append(("Rendimiento en móvil", 20, None if perf is None else round(20 * perf / 100),
              "PageSpeed móvil sin datos" if perf is None else f"PageSpeed móvil: {perf:.0f}/100"))
    seo = num(r1(f, "seo", "psi"))
    local = (1 if re.search(sec(meta)[0], tl) else 0) * 0.5 + (0.5 if (not ciudad or ciudad in tl) else 0)
    base = 0.5 * local + 0.5 * (1 if f["desc"] else 0)
    pts = round(15 * (0.7 * seo / 100 + 0.3 * local)) if seo is not None else round(15 * base)
    A.append(("Visibilidad en Google (SEO básico)", 15, pts,
              (f"PageSpeed SEO: {seo:.0f}/100; " if seo is not None else "") + f"título {'con' if local >= 1 else 'sin'} palabra clave y ciudad"))
    phone = bool(f["phones"]) or rmax(f, "enlaces_tel") > 0
    corp = [e for e in f["emails"] if not any(x in e for x in FREEMAIL)]
    c_pts = 5 * phone + 5 * d["whatsapp"] + 10 * d["booking_path"] + 3 * bool(corp) + 2 * d["has_cta"]
    A.append(("Contacto y cita", 25, min(25, c_pts),
              ", ".join(x for x, ok in (("teléfono", phone), ("WhatsApp", d["whatsapp"]), ("formulario o reserva", d["booking_path"]),
                                         ("correo propio", bool(corp)), ("botón de cita", d["has_cta"])) if ok) or "sin canales detectados"))
    A.append(("Idiomas", 10, None if not ext else (10 if d["english"] else 0),
              "no aplica" if not ext else ("versión en inglés detectada" if d["english"] else "sin versión en inglés")))
    m = 5 * ("Google Analytics" in t) + 3 * ("Google Tag Manager" in t) + 2 * ("Meta Pixel" in t)
    A.append(("Medición", 10, m, ", ".join(k for k in ("Google Analytics", "Google Tag Manager", "Meta Pixel") if k in t) or "sin medición detectada"))
    acc = num(r1(f, "accessibility", "psi"))
    sslp = 2 if (f["ssl_days"] is None or f["ssl_days"] >= 30) else 0
    tech = 4 * f["https"] + sslp + 2 * f["viewport"] + (2 if (acc is None and f["https"]) or (acc is not None and acc >= 80) else 0)
    A.append(("Confianza técnica", 10, min(10, tech),
              f"HTTPS {'sí' if f['https'] else 'no'}" + (f", accesibilidad {acc:.0f}/100" if acc is not None else "")))
    av = min(10, 5 * bool(d["booking_vendors"]) + 3 * bool(d["chat"]) + 2 * d["whatsapp"])
    A.append(("Canales disponibles fuera de horario", 10, av,
              ", ".join(sorted(d["booking_vendors"] | d["chat"])) + (" + WhatsApp" if d["whatsapp"] else "") if av else "ninguno detectado"))
    inc = [a for a in A if a[2] is not None]
    total = round(100 * sum(a[2] for a in inc) / sum(a[1] for a in inc)) if inc else 0
    return total, A

# ------------------------------------------------------------------ respuestas (prueba manual)
def load_respuestas(path="respuestas.csv"):
    out = defaultdict(list)
    if not os.path.exists(path): return out
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if (r.get("clinica") or "").strip() and (r.get("enviado") or "").strip(): out[r["clinica"].strip()].append(r)
    return out

def minutes(a, b):
    try:
        fmt = "%Y-%m-%d %H:%M"
        return int((datetime.strptime(b.strip(), fmt) - datetime.strptime(a.strip(), fmt)).total_seconds() // 60)
    except Exception:
        return None
def human(m):
    if m is None: return "sin respuesta"
    return f"{m} min" if m < 120 else f"{m // 60} h {m % 60:02d} min" if m < 2880 else f"{m // 1440} días"

# ------------------------------------------------------------------ análisis
def analyse(name, f, d, meta, med_load, resp):
    n = len(f["pages"]); obs, opp = [], []
    ciudad = meta.get("ciudad") or ""
    ext = (meta.get("pacientes_extranjeros") or "").lower() == "si"
    t = f["tech"]
    lp = d["load"]
    if lp is not None:
        extra = f"; mediana de las clínicas analizadas: {es(med_load)} s" if med_load else ""
        src = "Mediana de 3 cargas con navegador real" if r1(f, "carga_s_mediana") else "Medición con lectura simple"
        obs.append((f"La portada carga en {es(lp)} s{extra}", f"{src}, {f['date']}, servidor en la nube", "Media"))
    if d["psi_ok"]:
        p = lambda k: num(r1(f, k, "psi"))
        parts = [f"rendimiento {p('performance'):.0f}", f"SEO {p('seo'):.0f}" if p("seo") is not None else None,
                 f"accesibilidad {p('accessibility'):.0f}" if p("accessibility") is not None else None,
                 f"buenas prácticas {p('best_practices'):.0f}" if p("best_practices") is not None else None]
        lcp = p("lcp_s")
        obs.append(("Google PageSpeed (móvil), sobre 100: " + ", ".join(x for x in parts if x) +
                    (f"; contenido principal visible en {es(lcp, 1)} s" if lcp else ""), "Google PageSpeed Insights (Lighthouse)", "Alta"))
        if r1(f, "seo_fallos", "psi"): obs.append(("Fallos de SEO señalados por Google: " + r1(f, "seo_fallos", "psi").replace(" | ", "; "), "Google PageSpeed Insights", "Alta"))
    if d["render_ok"]:
        obs.append((f"Con navegador real: {pl(int(rmax(f, 'peticiones')),'petición','peticiones')}, {es(rmax(f, 'peso_kb') / 1024, 1)} MB, {pl(int(rmax(f, 'dominios_terceros')),'dominio de terceros','dominios de terceros')}, {pl(int(rmax(f, 'errores_consola')),'error en consola','errores en consola')}",
                    "Navegador Chromium, portada", "Media"))
        obs.append((f"Con navegador real: {pl(int(rmax(f, 'formularios_visibles')),'formulario visible','formularios visibles')}, botón de cita: {'sí' if d['has_cta'] else 'no'}; "
                    f"reserva online: {', '.join(sorted(d['booking_vendors'])) or 'no detectada'}; chat: {', '.join(sorted(d['chat'])) or 'no detectado'}",
                    "Navegador Chromium, portada y contacto", "Alta"))
    obs.append(("Web segura (HTTPS)" + (f", certificado válido {int(f['ssl_days'])} días más" if f["ssl_days"] is not None else "") +
                (" y adaptada a móvil" if f["viewport"] else "; sin adaptación a móvil detectada"), "Cabeceras, certificado y metaetiquetas", "Alta"))
    if f["title"]: obs.append((f"Título de la web: «{f['title']}»", "Etiqueta title de la portada", "Alta"))
    if f["desc"]: obs.append((f"Descripción para Google: «{f['desc'][:140]}»", "Metadescripción de la portada", "Alta"))
    if f["forms"] or f["booking"]:
        obs.append((f"Formulario en {len(f['forms'])} de {pg(n)} y texto de «pedir cita» en {len(f['booking'])}", "HTML de las páginas leídas", "Alta"))
    elif not d["booking_path"]:
        obs.append((f"Sin formulario, botón ni reserva de cita detectados en {pg(n)}" + ("" if f["contact_read"] else "; la página de contacto no se leyó"),
                    "HTML y navegador", conf_absent(f, d)))
    if t: obs.append(("Tecnologías visibles: " + ", ".join(sorted(t)), "Código de las páginas leídas; puede ser solo un enlace o widget", "Media"))
    if f["phones"]:
        parts = [f"{fmt_phone(p)} ({len(u)}/{n})" for p, u in sorted(f["phones"].items(), key=lambda x: -len(x[1]))[:4]]
        obs.append(("Teléfonos publicados en la web (páginas donde aparece): " + "; ".join(parts), "Páginas leídas", "Alta"))
    obs.append(("Correos publicados: " + ", ".join(sorted(f["emails"])) if f["emails"] else "No se detectó correo publicado",
                "Páginas leídas", "Alta" if f["emails"] else ("Media" if n >= 3 else "Baja")))
    if d["english"]:
        ev = list(f["english"]) + (["selector de idioma en el navegador"] if r1(f, "idioma_en") == "si" else [])
        obs.append(("Versión en inglés detectada (" + ", ".join(ev) + ")", "Código de las páginas y navegador", "Alta"))
    else:
        obs.append(("Sin versión en inglés detectada", "Sin idioma alternativo, enlace /en/, mapa del sitio ni ruta /en/", conf_absent(f, d)))
    if d["render_ok"] and (t.get("Google Analytics") or t.get("Meta Pixel") or t.get("Google Tag Manager")):
        obs.append(("Aviso de cookies: " + ("detectado" if r1(f, "cookie_banner") == "si" else "no detectado"), "Navegador, portada", "Media"))
    if d["g_hours"]: obs.append((f"Horario: {d['g_hours']}", "Google Maps", "Media"))
    if d["g_phone"]: obs.append((f"Teléfono en la ficha de Google: {d['g_phone']}", "Google Maps", "Media"))
    for v, u in f["errors"][:1]:
        obs.append((f"Una página no se pudo leer ({u}): {v[:80]}", "Lectura automática; puede ser un enlace roto o un bucle de redirecciones", "Media"))
    # ---- oportunidades
    if resp:
        tms = [minutes(r.get("enviado", ""), r.get("respondido", "")) if (r.get("respondido") or "").strip() else None for r in resp]
        bad = [m for m in tms if m is None or m > 1440]
        if bad: opp.append(("Reducir el tiempo de respuesta a consultas", f"En la prueba, {len(bad)} de {len(tms)} consultas {'tardó' if len(bad)==1 else 'tardaron'} más de 24 h o {'no recibió' if len(bad)==1 else 'no recibieron'} respuesta", "Alto", "Medio"))
    if d["english"] is False:
        opp.append(("Versión en inglés de las páginas clave (primera visita, urgencias, contacto)",
                    "No se detectó" + ("; hay pacientes extranjeros según opiniones públicas" if ext else ""), "Alto" if ext else "Medio", "Medio"))
    if not d["booking_path"]:
        opp.append(("Hacer visible la ruta de cita (formulario, WhatsApp o reserva online)", f"No se detectó en {pg(n)}" + ("" if f["contact_read"] else "; la página de contacto no se leyó"), "Alto", "Bajo"))
    elif not d["booking_vendors"]:
        opp.append(("Permitir pedir cita online sin llamar", "Hay formulario o texto de cita, pero no una agenda online (Doctoralia, Calendly u otra)", "Medio", "Medio"))
    perf = num(r1(f, "performance", "psi"))
    if perf is not None and perf < 90:
        opp.append(("Acelerar la web en móvil (imágenes, caché, scripts de terceros)",
                    f"PageSpeed móvil {perf:.0f}/100" + (f"; contenido principal en {es(num(r1(f, 'lcp_s', 'psi')), 1)} s" if num(r1(f, "lcp_s", "psi")) else ""),
                    "Alto" if perf < 50 else "Medio", "Medio"))
    elif perf is None and lp and med_load and lp >= 1.5 and lp >= 1.3 * med_load:
        opp.append(("Acelerar la portada (caché e imágenes optimizadas)", f"{es(lp)} s frente a una mediana de {es(med_load)} s", "Medio", "Bajo"))
    seo = num(r1(f, "seo", "psi"))
    if seo is not None and seo < 90:
        opp.append(("Corregir fallos de SEO señalados por Google", (r1(f, "seo_fallos", "psi") or f"PageSpeed SEO {seo:.0f}/100").replace(" | ", "; "), "Medio", "Bajo"))
    acc = num(r1(f, "accessibility", "psi"))
    if acc is not None and acc < 80:
        opp.append(("Mejorar la accesibilidad de la web", f"PageSpeed accesibilidad {acc:.0f}/100", "Bajo", "Medio"))
    if f["ssl_days"] is not None and f["ssl_days"] < 30:
        opp.append(("Renovar el certificado de seguridad de la web", f"Caduca en {int(f['ssl_days'])} días", "Alto", "Bajo"))
    ws = (meta.get("fines_semana_cerrados") or "").lower()
    ooh = bool(d["booking_vendors"] or d["chat"])
    if ws in ("si", "parcial") and not ooh:
        opp.append(("Respuesta automática por WhatsApp y enlace de cita fuera de horario",
                    ("Cierra fines de semana" if ws == "si" else "Cierra los domingos") + (" y ya tiene WhatsApp en la web" if d["whatsapp"] else "") +
                    "; no se detectó reserva online ni chat", "Alto" if ws == "si" else "Medio", "Bajo"))
    if t and (t.get("Google Analytics") or t.get("Meta Pixel")) and d["render_ok"] and r1(f, "cookie_banner") == "no":
        opp.append(("Revisar el aviso de cookies", "Hay analítica o píxel de publicidad y no se detectó banner de consentimiento (puede cargarse tras la primera visita); conviene que lo revise su asesor legal", "Medio", "Bajo"))
    free = [e for e in f["emails"] if any(x in e for x in FREEMAIL)]
    if free: opp.append(("Usar un solo correo profesional", f"Publica una dirección de correo gratuito ({free[0]})", "Bajo", "Bajo"))
    gp = re.sub(r"\D", "", d["g_phone"] or "")[-9:]
    if gp and f["phones"] and gp not in f["phones"]:
        opp.append(("Unificar teléfonos y elegir un canal principal", f"La ficha de Google muestra {fmt_phone(gp)}, que no aparece en la web", "Medio", "Bajo"))
    if n >= 5:
        for p, u in f["phones"].items():
            if len(u) / n <= 0.4 and p[:1] in "67":
                opp.append(("Mostrar el móvil/WhatsApp de forma coherente en todas las páginas", f"El {fmt_phone(p)} aparece solo en {len(u)} de {n} páginas", "Medio", "Bajo")); break
    if t and (d["booking_path"] or d["whatsapp"]):
        tools = ", ".join(k for k in ("Google Analytics", "Google Tag Manager", "Meta Pixel") if k in t)
        if tools: opp.append(("Medir las citas por origen (anuncio, Google, directorio)", f"Hay herramientas de medición ({tools}); hay que comprobar que llamadas, WhatsApp y formularios cuentan como conversión", "Medio", "Medio"))
    elif not (t.get("Google Analytics") or t.get("Google Tag Manager")):
        opp.append(("Instalar medición básica de visitas y solicitudes", "No se detectó Analytics ni Tag Manager", "Medio", "Bajo"))
    tl = f["title"].lower()
    if f["title"] and (not re.search(sec(meta)[0], tl) or (ciudad and ciudad.lower() not in tl) or re.search(r"[\U0001F300-\U0001FAFF]", f["title"])):
        opp.append(("Revisar el título de la web para Google", f"No incluye {sec(meta)[1]} y la ciudad, o lleva emoji", "Bajo", "Bajo"))
    if n <= 2 and not d["render_ok"]:
        opp.append(("Leer el resto de la web (tratamientos, precios, reserva)", f"Solo se {'leyó' if n == 1 else 'leyeron'} {pg(n)}", "Por determinar", "Bajo"))
    rank = {"Alto": 3, "Medio": 2, "Bajo": 1, "Por determinar": 0}
    opp.sort(key=lambda o: (-rank[o[2]], rank[o[3]]))
    return obs, opp

# ------------------------------------------------------------------ HTML
CSS = """
:root{--ink:#1d2433;--mut:#667085;--line:#e4e7ec;--bg:#f7f8fa;--ac:#0f6e6e;--ac2:#e8f3f3;--warn:#fff4d6}
*{box-sizing:border-box}body{font:15.5px/1.6 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);background:#fff;margin:0}
.wrap{max-width:860px;margin:0 auto;padding:28px 20px 60px}
.cover{background:linear-gradient(135deg,#0f6e6e,#134e5e);color:#fff;border-radius:14px;padding:26px 28px;display:flex;gap:26px;align-items:center;flex-wrap:wrap}
.cover h1{margin:0 0 6px;font-size:1.55rem;line-height:1.25}.cover p{margin:2px 0;opacity:.9;font-size:.92rem}
.gauge{--p:50;width:116px;height:116px;border-radius:50%;background:conic-gradient(#7ee0c3 calc(var(--p)*1%),rgba(255,255,255,.25) 0);display:grid;place-items:center;flex:none}
.gauge b{width:92px;height:92px;border-radius:50%;background:#134e5e;display:grid;place-items:center;font-size:2rem}
.gauge small{display:block;font-size:.65rem;font-weight:400;opacity:.8;margin-top:-6px;text-align:center}
h2{font-size:1.2rem;margin:2.2rem 0 .6rem;padding-bottom:.35rem;border-bottom:2px solid var(--ac2);color:var(--ac)}
h3{font-size:1rem;margin:1.2rem 0 .3rem}
table{border-collapse:collapse;width:100%;font-size:.88rem;margin:.6rem 0}th,td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
th{background:var(--bg);font-weight:600}tr{break-inside:avoid}
.banner{background:var(--warn);border:1px solid #e8c766;padding:10px 12px;border-radius:8px;font-size:.9rem}
.muted{color:var(--mut);font-size:.88rem}.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:.78rem;font-weight:600}
.Alto{background:#fde2e0;color:#a4261b}.Medio{background:#fff0cc;color:#8a5a00}.Bajo{background:#e1f3e6;color:#1f6b36}.PorD{background:#eee;color:#555}
.prio{display:grid;gap:10px}.prio div{border:1px solid var(--line);border-left:4px solid var(--ac);border-radius:8px;padding:10px 14px;background:#fff;break-inside:avoid}
.prio b{display:block}.bar{height:8px;border-radius:5px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;background:var(--ac)}
.shots{display:flex;gap:14px;align-items:flex-start;flex-wrap:wrap}.shots img{border:1px solid var(--line);border-radius:10px;max-width:100%}
.calc{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:14px 18px}
.calc label{display:block;margin:8px 0;font-size:.9rem}.calc input{width:120px;padding:6px 8px;border:1px solid #cbd0d8;border-radius:6px;margin-left:8px}
.calc output{display:block;margin-top:10px;font-size:1.05rem;font-weight:600;color:var(--ac)}
@media print{.no-print{display:none!important}body{font-size:12.5px}.wrap{padding:0}h2{break-after:avoid}.cover{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 .pill,.gauge,.bar i,th{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@page{size:A4;margin:14mm}
"""
CALC = """<section class="calc no-print"><h2 style="margin-top:0">Calculadora de impacto</h2>
<p class="muted">Sustituye los huecos por los datos reales de la clínica. No hay cifras precargadas: el resultado depende solo de lo que escribas.</p>
<label>Consultas que llegan fuera de horario por semana<input id="c" type="number" min="0" placeholder="ej.: 10"></label>
<label>% de ellas que se pierde por no recibir respuesta rápida<input id="p" type="number" min="0" max="100" placeholder="ej.: 30"></label>
<label>% de las atendidas a tiempo que acabaría pidiendo cita<input id="r" type="number" min="0" max="100" placeholder="ej.: 40"></label>
<label>Valor medio del primer tratamiento (€)<input id="v" type="number" min="0" placeholder="ej.: 150"></label>
<output id="o">Rellena los cuatro campos para ver la estimación.</output>
<script>function calc(){var g=function(i){return parseFloat(document.getElementById(i).value)};var c=g('c'),p=g('p'),r=g('r'),v=g('v');
if([c,p,r,v].some(isNaN)){return}var pac=c*4.33*(p/100)*(r/100);var eur=pac*v;
document.getElementById('o').textContent='≈ '+pac.toLocaleString('es-ES',{maximumFractionDigits:1})+' pacientes nuevos al mes y ≈ '+Math.round(eur).toLocaleString('es-ES')+' € al mes en primeras visitas';}
['c','p','r','v'].forEach(function(i){document.getElementById(i).addEventListener('input',calc)});</script></section>"""

def img(path, alt, w=None):
    if not os.path.exists(path): return ""
    b = base64.b64encode(open(path, "rb").read()).decode()
    return f"<figure style='margin:0'><img alt='{E(alt)}' src='data:image/jpeg;base64,{b}'" + (f" width='{w}'" if w else "") + f"><figcaption class='muted'>{E(alt)}</figcaption></figure>"

def chart(rows, me):
    h = 26 * len(rows) + 10; out = [f"<svg viewBox='0 0 640 {h}' width='100%' role='img' aria-label='Comparativa de puntuaciones'>"]
    for i, (label, sc, mine) in enumerate(rows):
        y = 6 + 26 * i; w = 380 * sc / 100
        out.append(f"<text x='0' y='{y + 15}' font-size='13' fill='#1d2433' font-weight='{700 if mine else 400}'>{E(label)}</text>"
                   f"<rect x='130' y='{y}' width='380' height='18' rx='4' fill='#e4e7ec'/><rect x='130' y='{y}' width='{w:.0f}' height='18' rx='4' fill='{'#0f6e6e' if mine else '#9bb8b8'}'/>"
                   f"<text x='520' y='{y + 14}' font-size='13' fill='#1d2433'>{sc}/100</text>")
    return "".join(out) + "</svg>"

def pill(x): return f"<span class='pill {'PorD' if x == 'Por determinar' else x}'>{E(x)}</span>"

def render(name, meta, f, d, obs, opp, total, areas, bench, resp):
    n = len(f["pages"]); top = opp[:3]; s = slug(name)
    r = [f"<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Informe - {E(name)}</title><style>{CSS}</style><body><div class='wrap'>"]
    r.append(f"<div class='cover'><div class='gauge' style='--p:{total}'><b>{total}<small>/100</small></b></div><div><h1>Informe de oportunidades digitales<br>{E(name)}</h1>"
             f"<p>{('Elaborado por ' + E(AUTOR) + ' · ') if AUTOR else ''}Datos del {E(f['date'])} · {pg(n)} leída{'' if n == 1 else 's'} de {E(f['base'])}</p>"
             "<p>Puntuación de presencia digital según señales públicas (no mide la calidad clínica)</p></div></div>")
    r.append("<p class='banner no-print' style='margin-top:14px'>Borrador automático: revisa los hallazgos de confianza media o baja antes de compartirlo.</p>")
    r.append("<h2>Resumen</h2>")
    if top:
        r.append(f"<p>{'La oportunidad con mejor relación impacto/esfuerzo' if len(top) == 1 else f'Las {len(top)} oportunidades con mejor relación impacto/esfuerzo'} (de {len(opp)} detectadas):</p><div class='prio'>" +
                 "".join(f"<div><b>{i}. {E(o[0])}</b><span class='muted'>{E(o[1])}.</span> Impacto {pill(o[2])} Esfuerzo {pill(o[3])}</div>" for i, o in enumerate(top, 1)) + "</div>")
    else:
        r.append("<p>No se detectaron oportunidades claras con los datos públicos leídos.</p>")
    r.append("<h2>Puntuación por áreas</h2><table><tr><th>Área</th><th style='width:90px'>Puntos</th><th style='width:160px'></th><th>Qué se ha valorado</th></tr>" +
             "".join(f"<tr><td>{E(a)}</td><td>{'—' if p is None else f'{p}/{m}'}</td><td>{'' if p is None else f'<div class=bar><i style=width:{100 * p / m:.0f}%></i></div>'}</td><td>{E(det)}</td></tr>" for a, m, p, det in areas) +
             "</table><p class='muted'>La puntuación suma solo las áreas aplicables y se reescala a 100. Es una guía para priorizar, no una auditoría.</p>")
    if len(bench) > 1:
        r.append(f"<h2>Comparativa con otras {sec(meta)[2]} de la zona</h2>" + chart(bench, name) +
                 f"<p class='muted'>Resultado entre {len(bench)} negocios analizados con los mismos criterios; las demás aparecen sin nombre.</p>")
    shots = img(f"shots/{s}-movil.jpg", "Portada en móvil", 220) + img(f"shots/{s}-escritorio.jpg", "Portada en ordenador", 520)
    if shots: r.append(f"<h2>Cómo se ve hoy la web</h2><div class='shots'>{shots}</div>")
    r.append("<h2>Lo que hemos observado</h2><table><tr><th>Hallazgo</th><th>Fuente</th><th style='width:80px'>Confianza</th></tr>" +
             "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in obs) + "</table>")
    if meta.get("notas"):
        r.append("<h3>Notas del analista</h3><ul>" + "".join(f"<li>{E(x.strip())}</li>" for x in meta["notas"].split("|") if x.strip()) + "</ul>")
    if resp:
        rows = ""
        for x in resp:
            m = minutes(x.get("enviado", ""), x.get("respondido", "")) if (x.get("respondido") or "").strip() else None
            rows += f"<tr><td>{E(x.get('canal', ''))}</td><td>{E(x.get('enviado', ''))}</td><td>{E(x.get('respondido', '') or '—')}</td><td>{E(human(m))}</td><td>{E(x.get('idioma', ''))}</td><td>{E(x.get('resolvio', ''))}</td></tr>"
        r.append("<h2>Prueba de respuesta</h2><p>Consultas reales enviadas como paciente potencial, con el tiempo hasta la primera respuesta.</p>"
                 "<table><tr><th>Canal</th><th>Enviada</th><th>Respondida</th><th>Tiempo</th><th>Idioma</th><th>¿Resolvió la duda?</th></tr>" + rows + "</table>")
    r.append("<h2>Oportunidades priorizadas</h2><p class='muted'>Impacto y esfuerzo son valoraciones cualitativas; el impacto en euros necesita datos de la clínica (calculadora más abajo).</p>"
             "<table><tr><th>Oportunidad</th><th>Por qué</th><th>Impacto</th><th>Esfuerzo</th></tr>" +
             "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{pill(c)}</td><td>{pill(dd)}</td></tr>" for a, b, c, dd in opp) + "</table>")
    r.append(CALC)
    r.append("<h2>Lo que no se puede saber desde fuera</h2><ul><li>Cuántas llamadas, mensajes y formularios recibe a la semana y cuántos quedan sin respuesta.</li>"
             "<li>Cuántos pacientes nuevos llegan por cada canal.</li><li>Qué porcentaje de las primeras consultas acaba en cita y en tratamiento, y su valor medio.</li>"
             + ("" if resp else "<li>Cuánto tarda el equipo en contestar y por qué canal (se mide con la prueba de respuesta).</li>") +
             "<li>Si la reserva online funciona de extremo a extremo: solo se han visto textos, widgets y enlaces.</li></ul>")
    r.append("<h2>Próximos pasos</h2><ol><li><strong>Revisar este informe con la clínica</strong> (15 minutos) y corregir lo que esté mal.</li>"
             "<li><strong>Medir dos semanas</strong> el tiempo de respuesta y las consultas por teléfono, WhatsApp y formulario.</li>"
             "<li><strong>Diagnóstico de un proceso en 10 días</strong>, con datos mínimos de agenda y consultas: mapa del proceso, tres oportunidades priorizadas con estimación conservadora y plan de prueba.</li></ol>")
    r.append("<h2>Cómo se ha hecho</h2><p class='muted'>Lectura de las páginas públicas de la web (respetando robots.txt), apertura con navegador real, medición con Google PageSpeed Insights y datos públicos de Google Maps. "
             "Cada hallazgo indica su fuente. Lo «no detectado» puede deberse a que la información está en una página que no se leyó o se carga de forma dinámica.</p></div></body></html>")
    return "".join(r)

def main():
    metas = {r["name"]: r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
    data = load(); resp_all = load_respuestas()
    all_f = {c: facts(rows) for c, rows in data.items()}
    all_d = {c: derived(f, metas.get(c, {})) for c, f in all_f.items()}
    loads = [d["load"] for d in all_d.values() if d["load"]]
    med = statistics.median(loads) if len(loads) >= 3 else None
    scores = {c: score(all_f[c], all_d[c], metas.get(c, {})) for c in all_f}
    os.makedirs("reports", exist_ok=True)
    index = ["<!doctype html><meta charset='utf-8'><title>Informes</title><style>body{font:16px system-ui;max-width:640px;margin:2rem auto}td,th{padding:6px 12px;text-align:left}</style><h1>Informes</h1><table><tr><th>Clínica</th><th>Puntuación</th></tr>"]
    for name, f in all_f.items():
        d, meta = all_d[name], metas.get(name, {})
        obs, opp = analyse(name, f, d, meta, med, resp_all.get(name, []))
        total, areas = scores[name]
        letters = iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        bench = sorted([(name if c == name else f"Clínica {next(letters)}", scores[c][0], c == name) for c in scores], key=lambda x: -x[1])
        if len(bench) > 1: bench = [(("Esta clínica" if m else l), sc, m) for l, sc, m in bench]
        open(f"reports/{slug(name)}.html", "w", encoding="utf-8").write(render(name, meta, f, d, obs, opp, total, areas, bench, resp_all.get(name, [])))
        index.append(f"<tr><td><a href='{slug(name)}.html'>{E(name)}</a> · <a href='{slug(name)}.pdf'>PDF</a></td><td>{total}/100</td></tr>")
        print("informe:", f"reports/{slug(name)}.html", f"puntuación {total}", f"({len(opp)} oportunidades)")
    open("reports/index.html", "w", encoding="utf-8").write("".join(index) + "</table>")
    resumen = {}
    for name in all_f:
        o, p = analyse(name, all_f[name], all_d[name], metas.get(name, {}), med, resp_all.get(name, []))
        resumen[name] = {"slug": slug(name), "puntuacion": scores[name][0], "areas": {a[0]: [a[2], a[1]] for a in scores[name][1]},
                         "oportunidades": [{"titulo": x[0], "porque": x[1], "impacto": x[2], "esfuerzo": x[3]} for x in p],
                         "telefono": (metas.get(name, {}).get("telefono_google") or "")}
    json.dump(resumen, open("reports/resumen.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs("history", exist_ok=True)
    hoy = datetime.now().strftime("%Y-%m-%d")
    prev = sorted(x for x in os.listdir("history") if x.endswith(".json") and x[:10] < hoy)
    snap = {n: {"puntuacion": v["puntuacion"], "oportunidades": [o["titulo"] for o in v["oportunidades"]]} for n, v in resumen.items()}
    json.dump(snap, open(f"history/{hoy}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if prev:
        old = json.load(open("history/" + prev[-1], encoding="utf-8")); ch = [f"# Cambios desde {prev[-1][:10]}\n"]
        for n, v in snap.items():
            o = old.get(n)
            if not o: ch.append(f"- {n}: clínica nueva ({v['puntuacion']}/100)"); continue
            dp = v["puntuacion"] - o["puntuacion"]
            nuevas = [t for t in v["oportunidades"] if t not in o["oportunidades"]]
            resu = [t for t in o["oportunidades"] if t not in v["oportunidades"]]
            if dp or nuevas or resu:
                ch.append(f"- {n}: {o['puntuacion']} -> {v['puntuacion']}" + (f"; nuevas: {', '.join(nuevas)}" if nuevas else "") + (f"; resueltas: {', '.join(resu)}" if resu else ""))
        if len(ch) == 1: ch.append("- Sin cambios.")
        open("reports/cambios.md", "w", encoding="utf-8").write("\n".join(ch) + "\n")

if __name__ == "__main__":
    main()
