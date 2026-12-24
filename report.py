#!/usr/bin/env python3
"""Convierte scan.db + clinics.csv en un informe HTML por clínica (carpeta reports/).
Reglas deterministas: cada hallazgo lleva fuente y confianza; lo no detectado se marca como tal.
Uso: python report.py clinics.csv "Antonio Pradas"
"""
import csv, html, os, re, sqlite3, statistics, sys
from collections import defaultdict
from datetime import datetime

AUTOR = sys.argv[2] if len(sys.argv) > 2 else ""
FREEMAIL = ("yahoo.", "gmail.", "hotmail.", "outlook.", "icloud.", "live.")
E = html.escape

def es(x, nd=2): return f"{x:.{nd}f}".replace(".", ",")
def pg(n): return f"{n} página" + ("" if n == 1 else "s")

def fmt_phone(d):
    return f"{d[:3]} {d[3:6]} {d[6:]}" if d[0] in "67" else f"{d[:3]} {d[3:5]} {d[5:7]} {d[7:]}"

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
    f["speed"] = float(one("dato", "tiempo_carga_s")) if one("dato", "tiempo_carga_s") else None
    f["n_speed"] = one("dato", "mediciones_n")
    f["https"] = one("dato", "https") == "True"
    f["viewport"] = one("dato", "viewport_movil") == "True"
    f["title"] = one("dato", "title") or ""
    f["desc"] = one("dato", "meta_description") or ""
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
    return f

def conf_absent(f):
    return "Media" if len(f["pages"]) >= 6 and f["contact_read"] else "Baja"

def analyse(name, f, meta, median_speed):
    n = len(f["pages"]); obs, opp = [], []
    ciudad = meta.get("ciudad") or ""
    ext = (meta.get("pacientes_extranjeros") or "").lower() == "si"
    # ---------- hallazgos ----------
    if f["speed"] is not None:
        extra = f"; mediana de las clínicas analizadas: {es(median_speed)} s" if median_speed else ""
        obs.append((f"La portada carga en {es(f['speed'])} s{extra}",
                    f"Mediana de {f['n_speed'] or 1} mediciones del {f['date']} desde un servidor en la nube", "Media"))
    obs.append(("Web segura (HTTPS) y adaptada a móvil" if f["https"] and f["viewport"] else
                f"HTTPS: {'sí' if f['https'] else 'no'}; adaptada a móvil: {'sí' if f['viewport'] else 'no detectada'}",
                "Cabeceras y metaetiquetas de la portada", "Alta"))
    if f["title"]: obs.append((f"Título de la web: «{f['title']}»", "Etiqueta title de la portada", "Alta"))
    if f["desc"]: obs.append((f"Descripción para Google: «{f['desc'][:140]}»", "Metadescripción de la portada", "Alta"))
    if f["forms"] or f["booking"]:
        obs.append((f"Formulario en {len(f['forms'])} de {pg(n)} y texto de «pedir cita» en {len(f['booking'])}",
                    "HTML de las páginas leídas", "Alta"))
    else:
        obs.append((f"Sin formulario ni texto de «pedir cita» detectados en {pg(n)}" +
                    ("" if f["contact_read"] else "; la página de contacto no se leyó"),
                    "HTML de las páginas leídas", conf_absent(f)))
    t = f["tech"]
    if t:
        obs.append(("Tecnologías visibles: " + ", ".join(sorted(t)), "Código de las páginas leídas; puede ser solo un enlace o widget", "Media"))
    if f["phones"]:
        parts = [f"{fmt_phone(p)} ({len(u)}/{n} págs.)" for p, u in sorted(f["phones"].items(), key=lambda x: -len(x[1]))[:4]]
        obs.append(("Teléfonos publicados en la web: " + "; ".join(parts), "Páginas leídas", "Alta"))
    if f["emails"]:
        obs.append(("Correos publicados: " + ", ".join(sorted(f["emails"])), "Páginas leídas", "Alta"))
    else:
        obs.append(("No se detectó correo publicado", "Páginas leídas", "Media" if n >= 3 else "Baja"))
    if f["english"]:
        obs.append(("Versión en inglés detectada (" + ", ".join(f["english"]) + ")", "Código de las páginas leídas", "Alta"))
    else:
        obs.append(("Sin versión en inglés detectada", "Sin idioma alternativo ni enlace /en/", conf_absent(f)))
    if meta.get("horario"):
        obs.append((f"Horario: {meta['horario']}", "Ficha de Google Maps (dato aportado por el analista)", "Media"))
    if meta.get("telefono_google"):
        obs.append((f"Teléfono en la ficha de Google: {meta['telefono_google']}", "Ficha de Google Maps (dato aportado por el analista)", "Media"))
    if f["errors"]:
        v, u = f["errors"][0]
        obs.append((f"Una página no se pudo leer ({u}): {v[:80]}", "Lectura automática; puede ser un enlace roto o un bucle de redirecciones de la web", "Media"))
    # ---------- oportunidades ----------
    if not f["english"]:
        opp.append(("Versión en inglés de las páginas clave (primera visita, urgencias, contacto)",
                    "No se detectó" + ("; hay pacientes extranjeros según opiniones públicas" if ext else ""),
                    "Alto" if ext else "Medio", "Medio"))
    if not (f["forms"] or f["booking"] or any(v in t for v in ("Doctoralia", "Clinic Cloud", "Calendly"))):
        opp.append(("Hacer visible la ruta de cita (formulario, WhatsApp o reserva online)",
                    f"No se detectó en {pg(n)}" + ("" if f["contact_read"] else "; la página de contacto no se leyó"),
                    "Alto", "Bajo"))
    if f["speed"] and median_speed and f["speed"] >= 1.5 and f["speed"] >= 1.3 * median_speed:
        opp.append(("Acelerar la portada (caché e imágenes optimizadas)",
                    f"{es(f['speed'])} s frente a una mediana de {es(median_speed)} s", "Medio", "Bajo"))
    ws = (meta.get("fines_semana_cerrados") or "").lower()
    if ws in ("si", "parcial"):
        opp.append(("Respuesta automática por WhatsApp y enlace de cita fuera de horario",
                    ("Cierra fines de semana" if ws == "si" else "Cierra los domingos") + (" y ya tiene WhatsApp en la web" if "WhatsApp" in t else ""),
                    "Alto" if ws == "si" else "Medio", "Bajo"))
    free = [e for e in f["emails"] if any(x in e for x in FREEMAIL)]
    if free:
        opp.append(("Usar un solo correo profesional", f"Publica una dirección de correo gratuito ({free[0]})", "Bajo", "Bajo"))
    gp = re.sub(r"\D", "", meta.get("telefono_google") or "")[-9:]
    if gp and f["phones"] and gp not in f["phones"]:
        opp.append(("Unificar teléfonos y elegir un canal principal",
                    f"La ficha de Google muestra {fmt_phone(gp)}, que no aparece en la web", "Medio", "Bajo"))
    if n >= 5:
        for p, u in f["phones"].items():
            if len(u) / n <= 0.4 and p[0] in "67":
                opp.append(("Mostrar el móvil/WhatsApp de forma coherente en todas las páginas",
                            f"El {fmt_phone(p)} aparece solo en {len(u)} de {n} páginas", "Medio", "Bajo")); break
    if t and (f["forms"] or f["booking"] or "WhatsApp" in t):
        opp.append(("Medir las citas por origen (anuncio, Google, directorio)",
                    "Hay herramientas de medición (" + ", ".join(sorted(k for k in t if k in ("Google Analytics", "Google Tag Manager", "Meta Pixel"))) +
                    "); hay que comprobar que llamadas, WhatsApp y formularios cuentan como conversión", "Medio", "Medio"))
    elif not any(k in t for k in ("Google Analytics", "Google Tag Manager")):
        opp.append(("Instalar medición básica de visitas y solicitudes", "No se detectó Analytics ni Tag Manager", "Medio", "Bajo"))
    tl = f["title"].lower()
    if f["title"] and (not re.search(r"dentist|dental", tl) or (ciudad and ciudad.lower() not in tl) or re.search(r"[\U0001F300-\U0001FAFF]", f["title"])):
        opp.append(("Revisar el título de la web para Google",
                    "No incluye «dentista/clínica dental» y la ciudad, o lleva emoji", "Bajo", "Bajo"))
    if n <= 2:
        opp.append(("Leer el resto de la web (tratamientos, precios, reserva)", f"Solo se leyó {pg(n)}" if n == 1 else f"Solo se leyeron {pg(n)}", "Por determinar", "Bajo"))
    rank = {"Alto": 3, "Medio": 2, "Bajo": 1, "Por determinar": 0}
    opp.sort(key=lambda o: (-rank[o[2]], rank[o[3]]))
    return obs, opp

CSS = """body{font:16px/1.55 system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 16px;color:#1c1c1c}
h1{font-size:1.6rem}h2{margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.2rem}
table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{border:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f4f4f4}.banner{background:#fff4d6;border:1px solid #e8c766;padding:10px;border-radius:6px}
.meta{color:#666}@media print{.banner{display:none}}"""

def render(name, meta, f, obs, opp):
    n = len(f["pages"]); top = opp[:3]
    r = [f"<!doctype html><html lang='es'><meta charset='utf-8'><title>Informe - {E(name)}</title><style>{CSS}</style><body>",
         f"<h1>Informe de oportunidades digitales — {E(name)}</h1>",
         f"<p class='meta'>{('Elaborado por ' + E(AUTOR) + ' · ') if AUTOR else ''}Datos del {E(f['date'])} · {pg(n)} leída{'' if n == 1 else 's'} de {E(f['base'])}</p>",
         "<p class='banner'>Borrador automático: revisa los hallazgos de confianza media o baja antes de compartirlo.</p>",
         "<h2>Resumen</h2>"]
    if top:
        r.append(f"<p>{'Esta es la oportunidad con mejor relación impacto/esfuerzo' if len(top) == 1 else f'Estas son las {len(top)} oportunidades con mejor relación impacto/esfuerzo'}:</p><ol>" +
                 "".join(f"<li><strong>{E(o[0])}.</strong> {E(o[1])}.</li>" for o in top) + "</ol>")
    else:
        r.append("<p>No se detectaron oportunidades claras con los datos públicos leídos.</p>")
    r.append("<h2>Lo que hemos observado</h2><table><tr><th>Hallazgo</th><th>Fuente</th><th>Confianza</th></tr>" +
             "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in obs) + "</table>")
    if meta.get("notas"):
        r.append("<h3>Notas del analista</h3><ul>" + "".join(f"<li>{E(x.strip())}</li>" for x in meta["notas"].split("|") if x.strip()) + "</ul>")
    r.append("<h2>Oportunidades priorizadas</h2><p>Impacto y esfuerzo son valoraciones cualitativas; el impacto en euros necesita datos de la clínica.</p>"
             "<table><tr><th>Oportunidad</th><th>Por qué</th><th>Impacto</th><th>Esfuerzo</th></tr>" +
             "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td><td>{E(d)}</td></tr>" for a, b, c, d in opp) + "</table>")
    r.append("<h2>Lo que no se puede saber desde fuera</h2><ul><li>Cuántas llamadas, mensajes y formularios recibe a la semana y cuántos quedan sin respuesta.</li>"
             "<li>Cuántos pacientes nuevos llegan por cada canal.</li><li>Qué porcentaje de las primeras consultas acaba en cita y en tratamiento, y su valor medio.</li>"
             "<li>Cuánto tarda el equipo en contestar y por qué canal.</li><li>Si la reserva online funciona de extremo a extremo: solo se han visto textos y enlaces.</li></ul>"
             "<p>La lectura automática no ejecuta scripts, por lo que puede no ver formularios, chats o idiomas que se cargan de forma dinámica.</p>")
    r.append("<h2>Próximos pasos</h2><ol><li><strong>Revisar este informe con la clínica</strong> (15 minutos) y corregir lo que esté mal.</li>"
             "<li><strong>Medir dos semanas</strong> el tiempo de respuesta y las consultas por teléfono, WhatsApp y formulario.</li>"
             "<li><strong>Diagnóstico de un proceso en 10 días</strong>, con datos mínimos de agenda y consultas: mapa del proceso, tres oportunidades priorizadas con estimación conservadora y plan de prueba.</li></ol></body></html>")
    return "".join(r)

if __name__ == "__main__":
    metas = {r["name"]: r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
    data = load()
    all_f = {c: facts(rows) for c, rows in data.items()}
    speeds = [f["speed"] for f in all_f.values() if f["speed"]]
    med = statistics.median(speeds) if len(speeds) >= 3 else None
    os.makedirs("reports", exist_ok=True)
    index = ["<!doctype html><meta charset='utf-8'><title>Informes</title><ul>"]
    for name, f in all_f.items():
        obs, opp = analyse(name, f, metas.get(name, {}), med)
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        open(f"reports/{slug}.html", "w", encoding="utf-8").write(render(name, metas.get(name, {}), f, obs, opp))
        index.append(f"<li><a href='{slug}.html'>{E(name)}</a></li>")
        print("informe:", f"reports/{slug}.html", f"({len(opp)} oportunidades)")
    open("reports/index.html", "w", encoding="utf-8").write("".join(index) + "</ul>")
