#!/usr/bin/env python3
"""Informe v4. Dos versiones por negocio:
  reports/<slug>.html           CLIENTE: solo hechos de confianza alta como hallazgos; lo dudoso va como pregunta.
  reports/interno/<slug>.html   INTERNO: todo, con notas de venta y lista de cosas que verificar a mano.
Uso: python informe.py clinics.csv "Tu nombre"   (después de scan.py, deep.py, render.py, psi.py, places.py)
"""
import interno as INT, oportunidades as OP, comercial as CO, evidencia as EV, hashlib, csv, html, json, os, re, sqlite3, statistics, sys
from collections import defaultdict
from datetime import datetime
import report as R

E = html.escape
es, num, slug, r1, rmax = R.es, R.num, R.slug, R.r1, R.rmax
CONF = {"alta": 2, "media": 1, "baja": 0}
IMP = {"Alto": 3, "Medio": 2, "Bajo": 1}
HORAS = {"Bajo": "1-4 horas", "Medio": "1-3 días", "Alto": "1-2 semanas"}
EFF = {"Bajo": 1, "Medio": 2, "Alto": 3}

def load_deep(path="scan.db"):
    dp = defaultdict(lambda: defaultdict(list))
    for c, key, v, u, conf in sqlite3.connect(path).execute("SELECT clinic,key,value,source_url,confidence FROM obs WHERE kind='deep'"):
        dp[c][key].append((v, u, conf))
    return dp
def dv(p, key, default=None):
    x = p.get(key); return x[0][0] if x else default
def dn(p, key):
    return num(dv(p, key))
def short(u):
    u = re.sub(r"^https?://(www\.)?", "", u or ""); return u if len(u) < 60 else u[:57] + "…"

# ------------------------------------------------------------------ puntuación ampliada
def score2(f, d, p, meta):
    _, A = R.score(f, d, meta)
    out = [(lab, mx * 0.8, None if pts is None else pts * 0.8, det) for lab, mx, pts, det in A]
    if p.get("paginas_analizadas"):
        pres = sum(1 for k in ("equipo", "opiniones", "faq", "precios", "primera_visita", "aseguradoras", "colegiado", "antes_despues") if p.get("confianza_" + k))
        svc = len(p.get("servicio", []))
        out.append(("Contenido y confianza", 10, round(10 * (0.5 * min(1, pres / 5) + 0.5 * min(1, svc / 8)), 1), f"{pres} señales de confianza y {svc} tratamientos con página o mención"))
        imgs, noalt = dn(p, "imagenes_portada") or 0, dn(p, "imagenes_sin_alt") or 0
        checks = [dv(p, "canonical") == "si", dv(p, "open_graph") == "si", dn(p, "h1_portada") == 1, dv(p, "schema_tipos", "ninguno") != "ninguno",
                  imgs == 0 or noalt / imgs < .3, (dn(p, "enlaces_rotos_n") or 0) == 0, (dn(p, "cabeceras_n") or 0) >= 2, not p.get("noindex"), (dn(p, "paginas_sin_descripcion") or 0) == 0]
        out.append(("Salud técnica del sitio", 10, round(10 * sum(checks) / len(checks), 1), f"{sum(checks)} de {len(checks)} comprobaciones superadas"))
    inc = [a for a in out if a[2] is not None]
    return (round(100 * sum(a[2] for a in inc) / sum(a[1] for a in inc)) if inc else 0), out

# ------------------------------------------------------------------ hallazgos
def finding(fid, area, title, ev, why, fix, impact, effort, kpi, hook="", ask=None):
    conf = min((CONF[c] for _, _, c in ev), default=1)
    return dict(id=fid, area=area, title=title, ev=ev, why=why, fix=fix, impact=impact, effort=effort, kpi=kpi, hook=hook,
                conf="alta" if conf == 2 else "media" if conf == 1 else "baja", ask=ask or ("¿Es correcto esto? " + ev[0][0]),
                prio=IMP[impact] ** 2 / EFF[effort] + IMP[impact] * .01)

def build(name, meta, f, d, p, resp, med_load, others, gb=None):
    n = len(f["pages"]); out = []; home = f["base"]
    ext = (meta.get("pacientes_extranjeros") or "").lower() == "si"
    ca = R.conf_absent(f, d).lower()
    sector = R.sec(meta)
    A = lambda t, s=home, c="alta": (t, s, c)
    if not d["booking_path"]:
        out.append(finding("cita", "Contacto y cita", "Hacer visible cómo pedir cita",
            [A(f"No encontramos formulario, botón de cita, agenda online ni chat en las {R.pg(n)} que leímos" + ("" if f["contact_read"] else " (la página de contacto no se pudo leer)"), home, ca)],
            "Un paciente nuevo decide en segundos. Si no ve cómo pedir cita, llama a la siguiente clínica del buscador.",
            ["Botón «Pedir cita» fijo en móvil que lleve a un formulario corto o a WhatsApp", "Formulario de 3 campos: nombre, teléfono y motivo", "Mensaje automático de confirmación por correo o WhatsApp"],
            "Alto", "Bajo", "Solicitudes de cita recibidas por la web a la semana", "Sin ruta de cita visible, el resto de mejoras de la web pierde efecto.",
            ask="¿Hay una forma de pedir cita en la web que no hayamos visto?"))
    elif not d["booking_vendors"]:
        out.append(finding("agenda", "Contacto y cita", "Permitir pedir cita online sin llamar",
            [A("Hay formulario o texto de cita, pero no detectamos una agenda online (Doctoralia, Calendly, Clinic Cloud u otra)", home, "media")],
            "Fuera del horario de atención es cuando muchos pacientes buscan cita; sin agenda online esa demanda espera al día siguiente o se va.",
            ["Activar la agenda online de vuestro software de gestión o de Doctoralia", "Enlazarla desde el botón principal de la portada y desde la ficha de Google", "Recordatorio automático 24 h antes para reducir ausencias"],
            "Medio", "Medio", "Citas reservadas online y porcentaje de ausencias", "Un paciente que busca cita a las 22:00 no debería esperar a mañana.",
            ask="¿Tenéis agenda online para pedir cita?"))
    elif dv(p, "cita_a_un_clic") == "no":
        out.append(finding("clic", "Contacto y cita", "Acercar la cita a un solo clic de la portada",
            [A("Desde la portada no vimos un enlace directo a un formulario o texto de cita", home, "media")], "Cada paso extra pierde pacientes, sobre todo en móvil.",
            ["Poner el botón de cita en la cabecera y en el primer pantallazo", "Enlazar directamente al formulario"], "Medio", "Bajo", "Porcentaje de visitas de portada que llegan al formulario",
            ask="¿La portada tiene un acceso directo para pedir cita?"))
    campos = [num(v) for v, u, c in p.get("form_campos", [])]
    if campos and max(campos) >= 7:
        u = next(u for v, u, c in p["form_campos"] if num(v) == max(campos))
        out.append(finding("formlargo", "Contacto y cita", "Acortar el formulario de contacto",
            [A(f"El formulario tiene {int(max(campos))} campos", u, "media")], "Cuantos más campos, menos formularios completados, y más aún desde el móvil.",
            ["Dejar nombre, teléfono y motivo como únicos obligatorios", "El resto, opcional o en la llamada"], "Medio", "Bajo", "Tasa de formularios enviados sobre formularios iniciados",
            ask="¿El formulario de contacto pide más de 6 datos?"))
    if p.get("form_consentimiento") and all(v == "no" for v, u, c in p["form_consentimiento"]):
        u = p["form_consentimiento"][0][1]
        out.append(finding("rgpd_form", "Confianza y legal", "Revisar el consentimiento en el formulario",
            [A("No detectamos una casilla de aceptación de la política de privacidad en el formulario", u, "media")],
            "Los formularios que recogen datos de salud o de contacto necesitan información de privacidad visible. Conviene que lo valide vuestro asesor de protección de datos.",
            ["Añadir texto de información básica y enlace a la política de privacidad", "Casilla de aceptación si vuestro asesor la considera necesaria"], "Medio", "Bajo", "Revisión realizada por el asesor",
            "Aviso breve, sin dramatizar: es una revisión, no una infracción confirmada.", ask="¿El formulario incluye la información de privacidad y la aceptación?"))
    ws = (meta.get("fines_semana_cerrados") or "").lower()
    if ws in ("si", "parcial") and not (d["booking_vendors"] or d["chat"]):
        out.append(finding("ooh", "Atención fuera de horario", "Atender fuera de horario con respuesta automática",
            [A(("Cierra fines de semana" if ws == "si" else "Cierra los domingos") + (" y ya tiene WhatsApp en la web" if d["whatsapp"] else "") + "; no detectamos agenda online ni chat", "Ficha de Google y web", "media")],
            "Las consultas que llegan cuando la clínica está cerrada esperan horas. Un mensaje automático con enlace a la cita recoge esa demanda.",
            ["WhatsApp Business con mensaje de ausencia y enlace a la cita", "Respuesta automática del formulario con plazo de respuesta"], "Alto" if ws == "si" else "Medio", "Bajo",
            "Consultas fuera de horario atendidas y convertidas en cita", ask="¿Atendéis consultas fuera de horario (fines de semana, noches)?"))
    if resp:
        tms = [R.minutes(r.get("enviado", ""), r.get("respondido", "")) if (r.get("respondido") or "").strip() else None for r in resp]
        bad = [m for m in tms if m is None or m > 1440]
        if bad:
            out.append(finding("resp", "Atención al paciente", "Responder a las consultas en menos de un día",
                [A(f"En una prueba con consultas reales, {len(bad)} de {len(tms)} consultas {'tardó' if len(bad) == 1 else 'tardaron'} más de 24 horas o {'no recibió' if len(bad) == 1 else 'no recibieron'} respuesta", "Prueba de respuesta propia", "alta")],
                "Quien pregunta precio o disponibilidad suele escribir a varias clínicas y se queda con la primera que contesta.",
                ["Una persona responsable de revisar formulario, correo y WhatsApp dos veces al día", "Respuesta automática inmediata con plazo y enlace a la cita", "Plantillas para las 5 preguntas más frecuentes"],
                "Alto", "Medio", "Tiempo hasta la primera respuesta (objetivo: menos de 2 horas laborables)", "Es el dato más difícil de discutir: es su propio comportamiento medido."))
    if d["english"] is False and ext:  # solo con indicio de demanda (pacientes extranjeros); nunca por defecto
        out.append(finding("en", "Idiomas", "Ofrecer las páginas clave en inglés",
            [A("No detectamos versión en inglés (ni enlace /en/, ni idioma alternativo, ni mapa del sitio). Que no la detectemos no demuestra que no exista", home, ca), ("Se ha indicado que la clínica atiende a pacientes extranjeros (dato de la ficha de la clínica)", "ficha de la clínica (clinics.csv)", "alta")], "Si hay pacientes extranjeros, buscar en inglés y no encontrar las páginas clave puede hacer que elijan otra clínica.",
            ["Traducir portada, primera visita, urgencias y contacto", "Marcar el idioma en la web para que Google la muestre a quien busca en inglés"], "Alto" if ext else "Medio", "Medio",
            "Visitas en inglés y consultas recibidas en inglés", ask="¿Atendéis pacientes en inglés y tenéis la web en ese idioma?"))
    perf = num(r1(f, "performance", "psi"))
    if perf is not None and perf < 90:
        out.append(finding("perf", "Rendimiento", "Acelerar la web en móvil",
            [A(f"PageSpeed de Google en móvil: {perf:.0f}/100" + (f"; el contenido principal tarda {es(num(r1(f, 'lcp_s', 'psi')), 1)} s" if num(r1(f, "lcp_s", "psi")) else ""), "Google PageSpeed Insights", "alta")],
            "Una web lenta en móvil pierde visitas antes de que carguen y posiciona peor.", ["Comprimir imágenes y servirlas en formato moderno", "Activar caché y compresión", "Retirar scripts de terceros que no se usen"],
            "Alto" if perf < 50 else "Medio", "Medio", "Puntuación PageSpeed móvil (objetivo: 90 o más) y tiempo de carga"))
    elif perf is None and d["load"] and med_load and d["load"] >= 2.5 and d["load"] >= 1.3 * med_load:
        out.append(finding("carga", "Rendimiento", "Acelerar la portada",
            [A(f"La portada carga en {es(d['load'])} s (mediana de 3 cargas) frente a {es(med_load)} s de media de las clínicas analizadas", "Medición propia", "media")],
            "Cada segundo extra aumenta el abandono.", ["Optimizar imágenes", "Activar caché"], "Medio", "Bajo", "Tiempo de carga de la portada"))
    kb, kbs = num(r1(f, "peso_kb")), [x for x in (gb or {}).get("pesos", []) if x]
    if kb and len(kbs) >= 3 and kb >= 1.5 * statistics.median(kbs) and kb >= 2000:
        out.append(finding("peso", "Rendimiento", "Aligerar el peso de la portada",
            [A(f"La portada descarga {es(kb / 1024, 1)} MB, frente a {es(statistics.median(kbs) / 1024, 1)} MB de mediana en las clínicas analizadas" + (f" y tarda {es(d['load'])} s en cargar" if d["load"] else ""), "Navegador (medición propia)", "alta")],
            "Más peso significa más espera en móvil y más datos para el paciente.", ["Comprimir y redimensionar las imágenes (formato WebP)", "Cargar las imágenes de abajo solo al hacer scroll", "Retirar vídeos o scripts que no se usen"], "Medio", "Bajo", "Peso de la portada (objetivo: por debajo de 1,5 MB)"))
    cat = r1(f, "campo_categoria", "psi")
    if cat in ("SLOW", "AVERAGE"):
        lcp = num(r1(f, "campo_lcp_s", "psi")); ev = A(f"Usuarios reales de Chrome (últimos 28 días): carga {'lenta' if cat == 'SLOW' else 'mejorable'}" + (f", contenido principal en {es(lcp, 1)} s" if lcp else "") + (" (datos de todo el dominio)" if r1(f, "campo_origen", "psi") == "si" else ""), "Google CrUX (usuarios reales)", "alta")
        hit = next((x for x in out if x["id"] == "perf"), None)
        if hit:
            hit["ev"].append(ev)
            if cat == "SLOW" and hit["impact"] != "Alto": hit["impact"] = "Alto"; hit["prio"] = IMP["Alto"] ** 2 / EFF[hit["effort"]] + 0.03
        else: out.append(finding("campo", "Rendimiento", "Mejorar la velocidad que perciben los pacientes", [ev], "Son mediciones de visitantes reales, no de un laboratorio: lo que viven vuestros pacientes.", ["Optimizar imágenes y retirar scripts de terceros", "Revisar el alojamiento"], "Alto" if cat == "SLOW" else "Medio", "Medio", "Categoría de experiencia real en PageSpeed (objetivo: rápida)"))
    if d["render_ok"] and r1(f, "primer_pantallazo_cta") is not None and not any(num(r1(f, k)) for k in ("primer_pantallazo_cta", "primer_pantallazo_tel", "primer_pantallazo_wa")):
        out.append(finding("pantallazo", "Contacto y cita", "Mostrar cómo contactar sin hacer scroll en el móvil",
            [A("En un móvil, la portada no muestra botón de cita ni teléfono o WhatsApp pulsables en el primer pantallazo (ver captura marcada)", "Navegador (iPhone 13)", "media")],
            "Más de la mitad de las visitas a clínicas llegan desde el móvil y deciden en segundos. Si no ven cómo contactar, se van.",
            ["Botón «Pedir cita» y botón de llamada fijos en la parte superior o inferior", "Enlace de WhatsApp visible"], "Alto", "Bajo", "Clics en teléfono, WhatsApp y cita desde móvil",
            ask="¿La portada en móvil tiene botón de cita o teléfono visible sin hacer scroll?"))
    rt, rn = num(r1(f, "rating", "google")), num(r1(f, "resenas_n", "google"))
    if rt is not None and rn is not None:
        mc = (gb or {}).get("mediana_resenas"); ev = []
        if rt < 4.4: ev.append(A(f"Nota en Google: {es(rt, 1)} con {int(rn)} opiniones", "Google Maps", "alta"))
        if mc and len((gb or {}).get("n_resenas", [])) >= 3 and rn < 0.5 * mc: ev.append(A(f"{int(rn)} opiniones en Google, frente a una mediana de {int(mc)} en las otras clínicas analizadas", "Google Maps", "alta"))
        if ev:
            out.append(finding("resenas", "Reputación", "Reforzar las opiniones en Google", ev, "Antes de llamar, el paciente compara nota y número de opiniones. Es el primer filtro de elección.",
                ["Pedir la opinión por WhatsApp con el enlace directo, el mismo día de la visita", "Responder a todas las opiniones, también a las buenas", "Un cartel con QR en recepción"], "Alto", "Bajo", "Opiniones nuevas al mes y nota media en Google"))
    if f["ssl_days"] is not None and f["ssl_days"] < 21:
        out.append(finding("ssl", "Confianza técnica", "Comprobar que el certificado de seguridad se renueva solo",
            [A(f"El certificado caduca en {int(f['ssl_days'])} días", home, "alta")], "Si caduca, el navegador avisa de «sitio no seguro» y los pacientes se van. Lo normal es que se renueve solo antes; si ya queda menos de tres semanas, conviene comprobar que esa renovación funciona.",
            ["Preguntar a quien aloja la web si la renovación automática está activa", "Renovar a mano si no lo está"], "Alto" if f["ssl_days"] < 8 else "Medio", "Bajo", "Días de validez restantes del certificado"))
    if p.get("noindex") or dv(p, "robots_bloquea_todo") == "si":
        u = (p.get("noindex") or p.get("robots_bloquea_todo"))[0][1]
        out.append(finding("noindex", "SEO", "La web pide a Google que no la muestre",
            [A("Hay una instrucción «noindex» o un robots.txt que bloquea todo el sitio", u, "media" if dv(p, "robots_bloquea_todo") == "si" else "alta")],
            "Si es intencionado (web en pruebas), no pasa nada; si no lo es, la clínica es invisible en Google.", ["Comprobar con quien mantiene la web si está activado a propósito", "Retirar la instrucción cuando la web esté lista"],
            "Alto", "Bajo", "Páginas indexadas en Google Search Console", ask="¿Hay alguna instrucción que impida que Google muestre vuestra web?"))
    tl = f["title"].lower(); ciudad = (meta.get("ciudad") or "").lower()
    seo_ev = []
    if f["title"] and not re.search(sector[0], tl): seo_ev.append(A(f"El título de la web («{f['title'][:70]}») no incluye el tipo de negocio", home))
    if f["title"] and ciudad and ciudad not in tl: seo_ev.append(A(f"El título no incluye la ciudad ({meta.get('ciudad')})", home))
    h1 = dn(p, "h1_portada")
    if h1 is not None and h1 != 1: seo_ev.append(A(f"La portada tiene {int(h1)} títulos principales (H1); lo recomendable es uno", home))
    if seo_ev:
        out.append(finding("titulo", "SEO local", "Ajustar título y encabezado para buscar «" + sector[1].strip("«»").split("/")[0] + " + ciudad»", seo_ev,
            "Es lo primero que lee Google y lo que se ve en el resultado de búsqueda.", ["Título del tipo «Tipo de clínica en Ciudad | Nombre» (hasta 60 caracteres)", "Un solo H1 con la misma idea"], "Medio", "Bajo", "Posición y clics para «dentista + ciudad» en Search Console"))
    meta_ev = []
    for k, txt in (("canonical", "No tiene etiqueta canónica (evita contenido duplicado)"), ("open_graph", "Faltan las etiquetas Open Graph (cómo se ve el enlace al compartirlo en WhatsApp y redes)")):
        if dv(p, k) == "no": meta_ev.append(A(txt, home))
    td = dn(p, "titulos_repetidos")
    if td and td >= 3: meta_ev.append(A(f"{int(td)} páginas comparten título con otra (cada página debería tener el suyo)", home, "media"))
    nd = dn(p, "paginas_sin_descripcion")
    if nd: meta_ev.append(A(f"{int(nd)} de {len(f['pages'])} páginas leídas no tienen descripción para Google", home))
    imgs, noalt = dn(p, "imagenes_portada") or 0, dn(p, "imagenes_sin_alt") or 0
    if imgs >= 4 and noalt / imgs >= .5: meta_ev.append(A(f"{int(noalt)} de {int(imgs)} imágenes de la portada no tienen texto alternativo (accesibilidad y SEO)", home))
    if meta_ev:
        out.append(finding("meta", "SEO local", "Completar las etiquetas básicas de la web", meta_ev, "Mejoran cómo aparece la clínica en Google, al compartir el enlace y para personas con discapacidad visual.",
            ["Descripción de 150 caracteres por página clave", "Texto alternativo en las imágenes principales", "Etiqueta canónica y Open Graph (la mayoría de gestores web lo hacen con un plugin)"], "Bajo", "Bajo", "Páginas con descripción y vista previa correcta al compartir"))
    if dv(p, "schema_tipos", "x") == "ninguno":
        out.append(finding("schema", "SEO local", "Añadir datos estructurados de la clínica",
            [A(f"No encontramos datos estructurados (schema.org) en las {R.pg(n)} leídas", home, "media")], "Permiten a Google mostrar horario, teléfono, dirección y valoraciones directamente en el resultado.",
            ["Marcar la clínica como «Dentist» con nombre, dirección, teléfono y horario", "Verificar con la prueba de resultados enriquecidos de Google"], "Medio", "Bajo", "Resultados enriquecidos detectados en Search Console", ask="¿La web tiene datos estructurados (schema.org) de la clínica?"))
    rotos = p.get("enlace_roto", [])
    if rotos:
        out.append(finding("rotos", "Salud técnica", "Arreglar enlaces rotos", [A(v.replace("404 ", "Página no encontrada: ").replace("410 ", "Página eliminada: "), u, "alta") for v, u, c in rotos[:4]],
            "Un enlace roto da mala impresión y Google lo penaliza.", ["Redirigir o corregir cada enlace"], "Medio", "Bajo", "Enlaces rotos detectados (objetivo: cero)"))
    g_ph = re.sub(r"\D", "", d["g_phone"] or "")[-9:]
    if g_ph and f["phones"] and g_ph not in {re.sub(r"\D", "", x)[-9:] for x in f["phones"]}:
        out.append(finding("nap", "SEO local", "Alinear el teléfono de Google con el de la web",
            [A(f"La ficha de Google muestra {R.fmt_phone(g_ph)}, y ese número no aparece en las páginas leídas de la web", "Google Maps y web", "media")],
            "Datos distintos entre web y Google confunden al paciente y a Google.", ["Decidir cuál es el principal y unificarlo en la web, la ficha de Google y los directorios"], "Medio", "Bajo", "Llamadas recibidas desde la ficha de Google",
            ask="¿El teléfono de la ficha de Google es el mismo que el de la web?"))
    if sector[0] and len(others) >= 2 and p.get("paginas_analizadas"):
        mine = {v for v, u, c in p.get("servicio", [])}
        counts = defaultdict(int)
        for op in others:
            for v in {v for v, u, c in op.get("servicio", [])}: counts[v] += 1
        gap = sorted(k for k, c in counts.items() if c >= max(2, len(others) // 2 + 1) and k not in mine)
        if gap:
            out.append(finding("trat", "Contenido", "Añadir páginas de los tratamientos que más se buscan",
                [A(f"No encontramos {', '.join(gap[:4])} en las {R.pg(n)} leídas, y sí aparecen en la mayoría de las otras clínicas analizadas", home, "media")],
                "Cada tratamiento es una búsqueda distinta; sin página propia, esa demanda va a la competencia.", ["Una página por tratamiento: qué es, para quién, cuánto dura, preguntas frecuentes y botón de cita", "Empezar por los 2 más rentables"], "Medio", "Medio",
                "Visitas a las páginas de tratamiento y solicitudes de cita desde ellas", ask=f"¿Ofrecéis {', '.join(gap[:3])}? ¿Tienen página propia en la web?"))
    ausentes = [lab for k, lab in (("equipo", "presentación del equipo"), ("opiniones", "opiniones o testimonios de pacientes"), ("faq", "preguntas frecuentes"), ("precios", "información de precios o presupuesto"), ("primera_visita", "oferta de primera visita")) if not p.get("confianza_" + k)]
    if p.get("paginas_analizadas") and len(ausentes) >= 3:
        out.append(finding("conf", "Contenido", "Reforzar lo que da confianza a un paciente nuevo",
            [A("No encontramos en las " + R.pg(n) + " leídas: " + ", ".join(ausentes), home, "media")], "Quien no os conoce necesita ver quién le va a atender, qué opinan otros y qué le va a costar.",
            ["Página de equipo con foto, especialidad y nº de colegiado", "Opiniones reales enlazadas a Google", "Sección de preguntas frecuentes y rango de precios o presupuesto sin compromiso"], "Medio", "Medio", "Tasa de solicitud de cita sobre visitas",
            ask="¿Tenéis en la web equipo, opiniones, preguntas frecuentes y precios o primera visita?"))
    leg = [lab for k, lab in (("aviso_legal", "aviso legal"), ("privacidad", "política de privacidad"), ("cookies", "política de cookies")) if p.get("paginas_analizadas") and not p.get("legal_" + k)]
    if leg:
        out.append(finding("legal", "Confianza y legal", "Revisar los textos legales de la web",
            [A("No encontramos enlazado(s): " + ", ".join(leg), home, "media")], "Son obligatorios para una web que recoge datos. Conviene que lo revise vuestro asesor; esto es una observación, no una conclusión legal.",
            ["Comprobar con el asesor que están publicados y enlazados en el pie de página"], "Medio", "Bajo", "Revisión realizada", ask="¿Tenéis aviso legal, política de privacidad y de cookies enlazados en el pie?"))
    if d["render_ok"] and (f["tech"].get("Google Analytics") or f["tech"].get("Meta Pixel")) and r1(f, "cookie_banner") == "no":
        out.append(finding("cookies", "Confianza y legal", "Revisar el aviso de cookies",
            [A("Hay analítica o píxel de publicidad y no vimos banner de consentimiento (puede aparecer solo en la primera visita)", home, "media")], "Si se cargan antes del consentimiento puede ser un problema de cumplimiento; lo debe validar vuestro asesor.", ["Revisar el banner de cookies con el asesor"], "Medio", "Bajo", "Revisión realizada",
            ask="¿La web muestra un aviso de cookies antes de cargar analítica o publicidad?"))
    if not (f["tech"].get("Google Analytics") or f["tech"].get("Google Tag Manager")):
        out.append(finding("medicion", "Medición", "Medir de dónde llegan las solicitudes de cita",
            [A("No detectamos Google Analytics ni Tag Manager", home, "media")], "Sin medición no se sabe qué canal trae pacientes ni se puede probar si una mejora funciona.", ["Instalar Analytics y marcar como objetivos el envío del formulario, el clic en teléfono y en WhatsApp"], "Medio", "Bajo", "Solicitudes de cita por origen",
            ask="¿Medís las visitas y las solicitudes de cita de la web?"))
    mail_ev = []
    if dv(p, "correo_generico"): mail_ev.append(A(f"La web publica un correo gratuito ({dv(p, 'correo_generico').split(', ')[0]})", home, "alta"))
    for k, lab in (("spf", "SPF"), ("dmarc", "DMARC")):
        for v, u, c in p.get(k, []):
            if v == "no" and c != "baja": mail_ev.append(A(f"El dominio no tiene registro {lab} (protege el correo contra suplantación y mejora que los mensajes lleguen a la bandeja de entrada)", u, c))
    if mail_ev:
        out.append(finding("correo", "Confianza técnica", "Profesionalizar el correo", mail_ev, "Los correos de confirmación y presupuesto pueden acabar en spam, y un correo gratuito resta credibilidad.", ["Correo con el dominio de la clínica", "Configurar SPF y DMARC con quien lleve el dominio"], "Bajo", "Bajo", "Porcentaje de correos entregados en bandeja de entrada"))
    yr = dn(p, "copyright_anio")
    if yr and yr <= datetime.now().year - 2:
        out.append(finding("mant", "Contenido", "Actualizar el pie de página y los contenidos",
            [A(f"El pie de la web indica © {int(yr)}", home, "media")], "Una fecha antigua da sensación de web abandonada.", ["Actualizar el año automáticamente y revisar los contenidos más antiguos"], "Bajo", "Bajo", "Fecha de la última actualización de contenidos"))
    sec_ev = []
    if dn(p, "cabeceras_n") == 0: sec_ev.append(A("La web no envía las cabeceras de seguridad habituales (HSTS, CSP, etc.)", home, "alta"))
    if dv(p, "servidor_expone_version"): sec_ev.append(A(f"El servidor muestra su versión ({dv(p, 'servidor_expone_version')[:40]})", home, "media"))
    if p.get("contenido_mixto"): sec_ev.append(A("Hay recursos cargados sin cifrar dentro de una página segura", p["contenido_mixto"][0][1], "media"))
    if sec_ev and (dn(p, "cabeceras_n") == 0 or len(sec_ev) > 1):
        out.append(finding("seg", "Confianza técnica", "Endurecer la seguridad básica de la web", sec_ev, "No es lo que más pesa para captar pacientes, pero protege la web y la reputación.", ["Pedir a quien aloja la web que active las cabeceras de seguridad estándar"], "Bajo", "Bajo", "Resultado en una prueba de cabeceras de seguridad"))
    if any(x["id"] == "peso" for x in out): out = [x for x in out if x["id"] != "carga"]
    return sorted(out, key=lambda x: -x["prio"])

def strengths(f, d, p, resp):
    s = []
    if f["https"]: s.append("Web segura (HTTPS) y adaptada a móvil" if f["viewport"] else "Web segura (HTTPS)")
    if d["english"]: s.append("Tiene versión en inglés")
    if d["booking_vendors"]: s.append("Agenda online: " + ", ".join(sorted(d["booking_vendors"])))
    if d["whatsapp"]: s.append("Canal de WhatsApp visible")
    if d["chat"]: s.append("Chat en la web")
    perf = num(r1(f, "performance", "psi"))
    if perf is not None and perf >= 90: s.append(f"Web rápida en móvil (PageSpeed {perf:.0f}/100)")
    elif d["load"] and d["load"] < 1: s.append(f"Portada rápida ({es(d['load'])} s)")
    if p.get("schema_tipos") and dv(p, "schema_tipos") != "ninguno": s.append("Datos estructurados para Google")
    rt, rn = num(r1(f, "rating", "google")), num(r1(f, "resenas_n", "google"))
    if rt is not None and rt >= 4.6 and rn and rn >= 50: s.append(f"Reputación sólida en Google ({es(rt, 1)} con {int(rn)} opiniones)")
    if r1(f, "campo_categoria", "psi") == "FAST": s.append("Los usuarios reales cargan la web rápido (datos de Chrome)")
    k = len(p.get("servicio", []))
    if k >= 6: s.append(f"Amplia oferta de tratamientos con contenido propio ({k})")
    for key, t in (("equipo", "Presenta a su equipo"), ("opiniones", "Muestra opiniones de pacientes"), ("primera_visita", "Ofrece primera visita")):
        if p.get("confianza_" + key): s.append(t)
    if dv(p, "redes"): s.append("Presencia en " + dv(p, "redes"))
    if resp:
        ok = [m for m in (R.minutes(r.get("enviado", ""), r.get("respondido", "")) for r in resp if (r.get("respondido") or "").strip()) if m is not None and m <= 120]
        if ok: s.append(f"Respondió en menos de 2 horas a {len(ok)} de {len(resp)} consultas de la prueba")
    return s[:6]

# ------------------------------------------------------------------ HTML
CSS = """
:root{--ink:#101828;--mut:#5b6678;--line:#dfe5ec;--soft:#f4f7f9;--acc:#0f766e;--acc2:#115e59;--warn:#b45309;--bad:#b42318;--ok:#0f766e;--blue:#1d4ed8}
*{box-sizing:border-box}body{margin:0;color:var(--ink);font:13.5px/1.55 -apple-system,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif;background:#fff}
@page{size:A4;margin:14mm 13mm}
.wrap{max-width:860px;margin:0 auto;padding:28px 22px}
h1,h2,h3{font-family:Georgia,"Times New Roman",serif;line-height:1.2;margin:0}
h2{font-size:24px;margin:34px 0 6px;padding-top:10px;border-top:3px solid var(--ink)}h3{font-size:16.5px}
p{margin:0 0 8px}.mut{color:var(--mut)}.sm{font-size:12px}
.cover{display:grid;grid-template-columns:1fr 190px;gap:28px;align-items:center;padding:34px 0 26px;border-bottom:1px solid var(--line)}
.kick{text-transform:uppercase;letter-spacing:.12em;font-size:11px;color:var(--acc);font-weight:700}
.cover h1{font-size:40px;margin:8px 0 10px}.lede{font-size:17px;max-width:46ch}
.gauge{text-align:center}.gauge b{display:block;font:700 12px sans-serif;color:var(--mut);margin-top:4px;text-transform:uppercase;letter-spacing:.08em}
.banner{background:#fff4e5;border:1px solid #f5c98b;color:#7a4a05;padding:10px 14px;border-radius:8px;margin:14px 0;font-size:12.5px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.box{border:1px solid var(--line);border-radius:10px;padding:14px 16px;background:#fff;break-inside:avoid}
.box.soft{background:var(--soft)}
.prio{display:grid;grid-template-columns:34px 1fr;gap:12px;padding:12px 0;border-bottom:1px solid var(--line);break-inside:avoid}
.prio:last-child{border:0}.num{width:30px;height:30px;border-radius:50%;background:var(--ink);color:#fff;font:700 14px/30px Georgia,serif;text-align:center}
.pill{display:inline-block;border-radius:99px;padding:1px 9px;font-size:11px;font-weight:700;margin-right:5px;background:var(--soft);color:var(--ink);border:1px solid var(--line)}
.pill.Alto{background:#fde8e6;color:var(--bad);border-color:#f7c6c1}.pill.Medio{background:#fff4e0;color:var(--warn);border-color:#f3d7a6}.pill.Bajo{background:#e6f4f1;color:var(--ok);border-color:#bfe3dc}
.pill.alta{background:#e6f4f1;color:var(--ok)}.pill.media{background:#fff4e0;color:var(--warn)}.pill.baja{background:#fde8e6;color:var(--bad)}
.card{border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:14px 0;break-inside:avoid;background:#fff}
.card .area{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--mut);font-weight:700}
.card dl{display:grid;grid-template-columns:120px 1fr;gap:6px 14px;margin:12px 0 0}.card dt{font-weight:700;color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.05em;padding-top:2px}.card dd{margin:0}
.card ul,.card ol{margin:0;padding-left:18px}.src{color:var(--mut);font-size:11.5px}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
.bar{height:9px;background:var(--soft);border-radius:5px;position:relative;margin:5px 0}.bar i{position:absolute;left:0;top:0;bottom:0;border-radius:5px;background:var(--acc)}.bar u{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--ink)}
.week{display:grid;grid-template-columns:100px 1fr;gap:14px;padding:12px 0;border-bottom:1px solid var(--line);break-inside:avoid}.week b{font-family:Georgia,serif;font-size:15px}
.calc input{width:100%;padding:8px;border:1px solid var(--line);border-radius:6px;font:inherit}.calc label{font-size:12px;color:var(--mut);display:block;margin-bottom:3px}
.res{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:12px}.res div{background:var(--soft);border-radius:8px;padding:10px 12px}.res b{display:block;font:700 20px Georgia,serif}
.shots{display:flex;gap:14px;align-items:flex-start}.shots img{border:1px solid var(--line);border-radius:8px;max-width:100%}
footer{margin-top:34px;padding-top:12px;border-top:1px solid var(--line);color:var(--mut);font-size:11.5px}
.internal h2{border-top-color:var(--bad)}.printonly{display:none}.fill{display:grid;grid-template-columns:1fr 130px;gap:6px 14px;margin:10px 0}.fill span{border-bottom:1px solid var(--ink);height:22px}
@media print{.calc button,.noprint{display:none}.printonly{display:block}.wrap{padding:0}h2{break-after:avoid}}
@media (max-width:640px){.cover,.grid2{grid-template-columns:1fr}.card dl{grid-template-columns:1fr}.res{grid-template-columns:1fr}.week{grid-template-columns:1fr}}
"""
CALC = """<div class="box printonly"><h3>Cuánto podría suponer</h3><p class="sm mut">Para rellenar con datos de la clínica (el informe no conoce vuestras consultas ni vuestros precios).</p>
<div class="fill"><div>Consultas nuevas al mes</div><span></span><div>% que hoy no acaba en cita</div><span></span><div>% de recuperadas que acepta tratamiento</div><span></span><div>Ingreso medio por paciente nuevo (€)</div><span></span></div>
<p class="sm">Pacientes recuperados al mes = consultas × % perdido × % recuperado × % que acepta. Probar con 10 % (prudente), 25 % (medio) y 40 % (optimista) de recuperación. Ingreso = pacientes × ingreso medio. Son escenarios, no promesas.</p></div>
<div class="box calc noprint"><h3>Cuánto podría suponer</h3>
<p class="sm mut">Rellena con datos de la clínica. No hay cifras por defecto: este informe no conoce vuestras consultas ni vuestros precios.</p>
<div class="grid2"><div><label for="c1">Consultas nuevas al mes (llamadas, WhatsApp, formulario)</label><input id="c1" type="number" min="0"></div>
<div><label for="c2">Porcentaje que hoy no acaba en cita (%)</label><input id="c2" type="number" min="0" max="100"></div>
<div><label for="c3">De las que se recuperan, porcentaje que acepta tratamiento (%)</label><input id="c3" type="number" min="0" max="100"></div>
<div><label for="c4">Ingreso medio por paciente nuevo (€)</label><input id="c4" type="number" min="0"></div></div>
<p class="sm mut" style="margin-top:10px">Tres escenarios según qué parte de las perdidas se recupera: prudente 10 %, medio 25 %, optimista 40 %.</p>
<div class="res"><div><span class="sm mut">Prudente</span><b id="r1">—</b><span class="sm mut" id="p1"></span></div><div><span class="sm mut">Medio</span><b id="r2">—</b><span class="sm mut" id="p2"></span></div><div><span class="sm mut">Optimista</span><b id="r3">—</b><span class="sm mut" id="p3"></span></div></div>
<p class="sm mut" style="margin-top:8px">Fórmula: consultas × % perdido × % recuperado × % que acepta × ingreso medio. Son escenarios, no promesas.</p>
<button type="button" id="ej" class="noprint" style="margin-top:6px;border:1px solid var(--line);background:#fff;border-radius:6px;padding:6px 10px;cursor:pointer">Ver con datos de ejemplo (no son de esta clínica)</button></div>
<script>(function(){var g=function(i){return document.getElementById(i)};function f(){var a=+g('c1').value,b=+g('c2').value/100,c=+g('c3').value/100,d=+g('c4').value;
[['1',.1],['2',.25],['3',.4]].forEach(function(s){var pac=a*b*s[1]*c;g('r'+s[0]).textContent=(a&&b&&c&&d)?Math.round(pac*d).toLocaleString('es-ES')+' €/mes':'—';g('p'+s[0]).textContent=(a&&b&&c&&d)?' ≈ '+(Math.round(pac*10)/10).toLocaleString('es-ES')+' pacientes/mes':''})}
['c1','c2','c3','c4'].forEach(function(i){g(i).addEventListener('input',f)});g('ej').addEventListener('click',function(){g('c1').value=60;g('c2').value=30;g('c3').value=40;g('c4').value=500;f()})})();</script>"""

def gauge(score):
    c = 2 * 3.14159 * 54; col = "#0f766e" if score >= 70 else "#b45309" if score >= 45 else "#b42318"
    return (f'<svg viewBox="0 0 130 130" width="170" role="img" aria-label="Puntuación {score} de 100"><circle cx="65" cy="65" r="54" fill="none" stroke="#e8edf2" stroke-width="12"/>'
            f'<circle cx="65" cy="65" r="54" fill="none" stroke="{col}" stroke-width="12" stroke-linecap="round" stroke-dasharray="{c * score / 100:.1f} {c:.1f}" transform="rotate(-90 65 65)"/>'
            f'<text x="65" y="72" text-anchor="middle" font-family="Georgia,serif" font-size="38" font-weight="700" fill="#101828">{score}</text><text x="65" y="92" text-anchor="middle" font-size="11" fill="#5b6678">de 100</text></svg>')

def pills(x): return f'<span class="pill {x["impact"]}">Impacto {x["impact"].lower()}</span><span class="pill {x["effort"]}">Esfuerzo {x["effort"].lower()} · {HORAS[x["effort"]]}</span>'

def card(x, i, internal):
    ev = "".join(f"<li>{E(t)} <span class='src'>— {E(short(s))}" + (f" · <span class='pill {c}'>confianza {c}</span>" if internal or c != 'alta' else "") + "</span></li>" for t, s, c in x["ev"])
    h = f"<dt>Nota de venta</dt><dd>{E(x['hook'])}</dd>" if internal and x["hook"] else ""
    return (f'<div class="card"><div class="area">{E(x["area"])}</div><h3>{i}. {E(x["title"])}</h3><p style="margin-top:6px">{pills(x)}</p><dl>'
            f'<dt>Qué vimos</dt><dd><ul>{ev}</ul></dd><dt>Por qué importa</dt><dd>{E(x["why"])}</dd>'
            f'<dt>Cómo se arregla</dt><dd><ol>{"".join(f"<li>{E(s)}</li>" for s in x["fix"])}</ol></dd><dt>Cómo medirlo</dt><dd>{E(x["kpi"])}</dd>{h}</dl></div>')

def plan(fs):
    w = {1: [], 2: [], 3: [], 4: []}
    for x in fs:
        k = 1 if x["effort"] == "Bajo" and len(w[1]) < 3 else 2 if x["effort"] != "Alto" and len(w[2]) < 3 else 3 if len(w[3]) < 3 else 4
        w[k].append(x)
    titles = {1: ("Semana 1", "Arreglos rápidos"), 2: ("Semana 2", "Mejoras de contenido y contacto"), 3: ("Semana 3", "Mejoras mayores"), 4: ("Semana 4", "Medir y ajustar")}
    rows = []
    for k in (1, 2, 3):
        if w[k]: rows.append(f'<div class="week"><div><b>{titles[k][0]}</b><div class="sm mut">{titles[k][1]}</div></div><ul style="margin:0;padding-left:18px">{"".join(f"<li>{E(x['title'])} <span class=sm mut>({HORAS[x['effort']]})</span></li>" for x in w[k])}</ul></div>')
    rows.append('<div class="week"><div><b>Semana 4</b><div class="sm mut">Medir y ajustar</div></div><p style="margin:0">Comparar con el punto de partida: solicitudes de cita, tiempo de respuesta y visitas desde Google. Decidir qué se mantiene y qué se corrige.</p></div>')
    return "".join(rows)

def areabars(A, others_A):
    out = []
    for lab, mx, pts, det in A:
        if pts is None: continue
        med = statistics.median([o[2] / o[1] for oa in others_A for o in oa if o[0] == lab and o[2] is not None] or [None]) if others_A else None
        out.append(f'<div style="margin-bottom:10px"><div style="display:flex;justify-content:space-between"><b>{E(lab)}</b><span class="mut">{round(pts)}/{round(mx)}</span></div><div class="bar"><i style="width:{100 * pts / mx:.0f}%"></i>' + (f'<u style="left:{100 * med:.0f}%" title="Mediana de las demás"></u>' if med is not None else "") + f'</div><div class="sm mut">{E(det)}</div></div>')
    return "".join(out)


def eur(x): return f"{x:,.0f}".replace(",", ".") + " €"
ESTADO = {"calculable": "Impacto calculable con datos de la clínica", "pendiente_datos": "Impacto pendiente de datos",
          "indirecto": "Impacto indirecto", "sin_cuantificar": "Sin impacto económico cuantificable por ahora"}

def econ_html(ops, internal):
    """Sección de impacto económico. Cliente: cifras solo si hay datos reales. Interno: también hipótesis, rotuladas."""
    if not ops: return ""
    calc = [o for o in ops if o["calculo"]]; real = [o for o in calc if o["estado"] == "calculable"]
    h = ["<p class='mut'>Separamos tres cosas: lo que se ha medido, lo que se podría recuperar y lo que es potencial de crecimiento. <b>Ninguna cifra de esta sección es una pérdida demostrada</b>: eso solo puede confirmarse con vuestros datos.</p>"]
    show = calc if internal else real
    for o in show:
        e = o["calculo"]["escenarios"]; hyp = o["estado"] != "calculable"
        if hyp:
            rows = "".join(f"<tr><td>{n.capitalize()}</td><td>{eur(e[n]['margen_mensual'])}</td><td>{eur(e[n]['neto_mensual'])}</td></tr>" for n in econ_ESC)
            tabla = f"<p class='sm'><b>Datos insuficientes para calcular el ROI.</b> Faltan: {E('; '.join(o['faltan']) or 'datos de la clínica')}.</p><p class='sm mut'>Ilustración con hipótesis (no es un resultado ni un ROI):</p><table><tr><th>Escenario</th><th>Margen/mes ilustrativo</th><th>Tras coste/mes ilustrativo</th></tr>{rows}</table>"
        else:
            rows = "".join(f"<tr><td>{n.capitalize()}</td><td>{eur(e[n]['margen_mensual'])}</td><td>{eur(e[n]['neto_mensual'])}</td><td>{eur(e[n]['neto_anual_referencia'])}</td><td>{'—' if e[n]['meses_recuperacion'] is None else str(e[n]['meses_recuperacion']).replace('.', ',') + ' meses'}</td></tr>" for n in econ_ESC)
            tabla = f"<table><tr><th>Escenario</th><th>Margen/mes</th><th>Tras coste/mes</th><th>Referencia anual*</th><th>Recuperación</th></tr>{rows}</table>"
        pv, pc, po = e["probable"]["variables"], e["conservador"]["variables"], e["optimista"]["variables"]
        def _v(k):
            pct = k in ("conversion", "pct_recuperable", "incremento"); m = 100 if pct else 1; u = " %" if pct else ""
            if k in OP.EFECTO: return f"{pc[k]*m:g}–{po[k]*m:g}{u} según escenario <span class='mut'>(hipótesis de efecto; se mide después)</span>"
            return f"{pv[k]*m:g}{u} <span class='mut'>({'hipótesis' if k in o['hipotesis'] else 'dato de la clínica'})</span>"
        vars_ = "".join(f"<li><b>{E(OP.PIDE[k])}</b>: {_v(k)}</li>" for k in OP.VARS[o["modelo"]])
        h.append(f"<div class='box' style='margin-top:12px'><h3>{E(o['nombre'])} <span class='pill'>Clase {o['clase']}: oportunidad recuperable</span>{'<span class=\'pill Medio\'>Hipótesis</span>' if hyp else ''}</h3>"
                 f"<p class='sm'>{E(o['evidencia'][0])}</p><p class='sm mut'>Fórmula: {E(o['calculo']['formula'])}. Margen de contribución, no facturación.</p><ul class='sm' style='padding-left:18px;margin:4px 0'>{vars_}</ul>"
                 f"{tabla}"
                 f"<p class='sm mut'>Solución: {E(o['solucion_nombre'])}. Coste inicial {eur(e['probable']['coste_inicial'])} y {eur(e['probable']['coste_mensual'])}/mes{' (estimaciones, a presupuestar)' if o['costes_son_hipotesis'] else ''}. {'' if hyp else '*Anual = mensual × 12 suponiendo que el resultado se mantiene constante, algo que no está garantizado.'}</p><p class='sm mut'>Prioridad: {E(o['motivo_prioridad'])}.</p></div>")
    if calc:
        h.append(f"<p class='sm'><b>Total sin duplicar solapes</b> (escenario probable, una mejora por grupo): {eur(OP.total(ops))}/mes tras costes{'' if real else ' (solo con hipótesis; no es un dato de la clínica)'}." + ("" if internal or real else " Las cifras estimadas se presentan cuando tengamos vuestros datos.") + "</p>" if (internal or real) else "")
    pend = [o for o in calc if o["estado"] == "pendiente_datos"]
    if pend and not internal:
        falt = sorted({f for o in pend for f in o["faltan"]})
        h.append("<div class='box soft' style='margin-top:12px'><h3>Para cuantificarlo necesitamos de vosotros</h3><ul class='sm' style='padding-left:18px;margin:6px 0 0'>" + "".join(f"<li>{E(x[0].upper()+x[1:])}</li>" for x in falt) + "</ul></div>")
    sin = [o for o in ops if not o["calculo"]]
    if sin:
        h.append("<h3 style='margin-top:16px'>Mejoras sin cifra económica</h3><table><tr><th>Mejora</th><th>Estado</th></tr>" + "".join(f"<tr><td>{E(o['nombre'])}</td><td class='sm'>{E(ESTADO[o['estado']])}</td></tr>" for o in sin) + "</table><p class='sm mut'>No forzamos una cifra: son mejoras útiles cuyo efecto en ingresos es indirecto o no medible desde fuera.</p>")
    return "".join(h)
econ_ESC = ("conservador", "probable", "optimista")

def build_page(name, meta, f, d, p, score, A, fs, others_A, ranks, resp, internal, author, strong, ops=None, cov=None):
    s = slug(name); alta = [x for x in fs if x["conf"] == "alta"]; media = [x for x in fs if x["conf"] != "alta"]
    shown = fs if internal else alta
    top = shown[:3]
    pos = (f"Puesto <b>{ranks[0]}</b> de <b>{ranks[1]}</b> clínicas analizadas" if ranks[1] < 10 else f"Mejor que el <b>{round(100 * (ranks[1] - ranks[0]) / (ranks[1] - 1))} %</b> de las <b>{ranks[1]}</b> clínicas analizadas")
    head = ("No hemos detectado fallos relevantes con los datos disponibles." if not top else
            f"La mayor oportunidad: {top[0]['title'][0].lower() + top[0]['title'][1:]}." if top[0]["impact"] != "Bajo" else
            "La presencia digital es sólida; lo que queda son ajustes de detalle.")
    h = [f"<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{'INTERNO · ' if internal else ''}Informe · {E(name)}</title><style>{CSS}</style><body class='{'internal' if internal else ''}'><div class='wrap'>"]
    if internal: h.append("<div class='banner'><b>Versión interna — no enviar a la clínica.</b> Incluye hallazgos de confianza media, notas de venta y la lista de comprobaciones manuales.</div>")
    h.append(f"<div class='cover'><div><div class='kick'>Informe de oportunidades digitales</div><h1>{E(name)}</h1><p class='lede'>{E(head)}</p><p class='sm mut'>Elaborado por {E(author)} · datos de {E(f['date'])} · {R.pg(len(f['pages']))} leídas de {E(short(f['base']))}</p></div>"
             f"<div class='gauge'>{gauge(score)}<b>Presencia digital</b></div></div>")
    h.append("<p class='sm mut' style='margin-top:10px'>Informe basado en información pública de la web y de Google. La puntuación mide presencia digital y atención al paciente, no la calidad clínica. Cada hallazgo indica su fuente.</p>")
    if cov:
        h.append(f"<div class='box' style='margin-top:10px'><h3>Cobertura de la auditoría: {E(cov['nivel'])}</h3><p class='sm' style='margin:4px 0'>{E(cov['aviso'])}</p><p class='sm mut' style='margin:0'>Páginas detectadas: {cov['detectadas']} · visitadas: {cov['visitadas']} · leídas: {cov['leidas']} · errores de lectura: {cov['errores']} · redirecciones problemáticas: {cov['redirecciones']} · bloqueadas: {cov['bloqueadas']} · formularios detectados: {cov['formularios']}. <b>No verificable desde fuera:</b> {E(' '.join(cov['no_verificable']))} La cobertura no mide la calidad de la clínica.</p></div>")
    # 1. resumen
    h.append("<h2>1. Resumen</h2><div class='grid2'><div class='box soft'><h3>Lo que ya funciona</h3><ul style='margin:8px 0 0;padding-left:18px'>" + ("".join(f"<li>{E(x)}</li>" for x in strong) or "<li>Aún no hay suficientes datos para destacar puntos fuertes.</li>") + "</ul></div>"
             f"<div class='box soft'><h3>Dónde está respecto a la zona</h3><p style='margin:8px 0 4px'>{pos} con los mismos criterios (las demás van sin nombre).</p><p class='sm mut'>La línea negra de cada barra marca la mediana de las demás.</p></div></div>")
    h.append("<h3 style='margin-top:20px'>Las tres prioridades</h3>")
    for i, x in enumerate(top, 1):
        h.append(f"<div class='prio'><div class='num'>{i}</div><div><b>{E(x['title'])}</b><div class='sm' style='margin:2px 0 5px'>{E(x['ev'][0][0])}</div>{pills(x)}</div></div>")
    if not top: h.append("<p class='mut'>Sin prioridades claras con los datos actuales.</p>")
    h.append("<h2>2. Puntuación por áreas</h2><div class='box'>" + areabars(A, others_A) + "<p class='sm mut' style='margin-top:6px'>Cada área suma puntos según señales públicas; las áreas sin datos no cuentan y el total se reescala a 100.</p></div>")
    shots = "".join(f'<img src="{E(path)}" alt="{alt}" style="width:{w}px">' for path, alt, w in (("../shots/%s-movil-anotada.jpg" % s if os.path.exists("shots/%s-movil-anotada.jpg" % s) else "../shots/%s-movil.jpg" % s, "Portada en móvil (verde: contacto visible sin hacer scroll)", 200), ("../shots/%s-escritorio.jpg" % s, "Portada en ordenador", 480)) if os.path.exists(path.replace("../", "").replace("shots/", "shots/")))
    if shots: h.append(f"<h2>3. Cómo se ve hoy la web</h2><div class='shots'>{shots}</div>")
    h.append(f"<h2>{4 if shots else 3}. Hallazgos en detalle</h2><p class='mut'>Ordenados de más a menos rentable (impacto frente a esfuerzo).</p>")
    h.extend(card(x, i, internal) for i, x in enumerate(shown, 1))
    if not shown: h.append("<p class='mut'>No hay hallazgos de confianza alta.</p>")
    k = 5 if shots else 4
    h.append(f"<h2>{k}. Plan de 30 días</h2>" + plan(shown))
    if internal:
        h.append(f"<h2>{k + 1}. Anexo interno de negocio</h2>" + INT.seccion(ops, cov, name)); k += 1
    h.append(f"<h2>{k + 1}. Impacto económico</h2>" + econ_html(ops, internal) + "<h3 style='margin-top:18px'>Con vuestros datos</h3>" + CALC)
    if media and not internal:
        h.append(f"<h2>{k + 2}. Por confirmar con vosotros</h2><p class='mut'>Cosas que no hemos podido comprobar con seguridad desde fuera. Vosotros lo sabéis mejor.</p><div class='box'><ul style='margin:0;padding-left:18px'>" + "".join(f"<li>{E(x['ask'])}</li>" for x in media) + "</ul></div>"); k += 1
    h.append(f"<h2>{k + 2}. Cómo se ha hecho y límites</h2><p class='sm'>Lectura de páginas públicas de la web respetando robots.txt, apertura con navegador real, datos de Google PageSpeed Insights y de Google Maps cuando están disponibles. {'Prueba de respuesta con consultas reales como paciente. ' if resp else ''}"
             "Desde fuera <b>no se puede saber</b>: cuántas consultas recibe la clínica, cuántas quedan sin respuesta, la tasa de aceptación de tratamientos ni los ingresos. Por eso el cálculo económico se deja en blanco para que lo rellene la clínica. Los hallazgos marcados como «por confirmar» pueden ser un error nuestro: la ausencia de algo se afirma solo sobre las páginas leídas.</p>")
    if resp:
        rows = ""
        for r in resp:
            m = R.minutes(r.get("enviado", ""), r.get("respondido", "")) if (r.get("respondido") or "").strip() else None
            rows += f"<tr><td>{E(r.get('canal', ''))}</td><td>{E(r.get('enviado', ''))}</td><td>{E(R.human(m))}</td><td>{E(r.get('idioma', ''))}</td><td>{E(r.get('resolvio', ''))}</td></tr>"
        h.append(f"<h3 style='margin-top:18px'>Prueba de respuesta</h3><table><tr><th>Canal</th><th>Enviada</th><th>Tiempo</th><th>Idioma</th><th>¿Resolvió?</th></tr>{rows}</table>")
    h.append("<h2>Anexo: evidencias de los hallazgos</h2><table><tr><th>Dato</th><th>Fuente</th><th>Confianza</th></tr>" + "".join(f"<tr><td>{E(t)}</td><td class='src'>{E(short(s))}</td><td><span class='pill {c}'>{c}</span></td></tr>" for x in shown for t, s, c in x["ev"]) + "</table>")
    if internal:
        h.append("<div class='internal'><h2>Notas internas</h2><div class='grid2'><div class='box'><h3>Cómo abrir la conversación</h3><p class='sm'>Empieza por la prioridad 1 si es de confianza alta. Frase: «He mirado cómo atienden las clínicas de la zona a pacientes nuevos y en la vuestra vi una cosa concreta: " + E(top[0]['ev'][0][0] if top else '—') + ".» Pregunta, no afirmes.</p><h3>No digas</h3><ul class='sm' style='padding-left:18px;margin:0'><li>Nada que sea de confianza media o baja como si fuera un hecho.</li><li>Cifras de pacientes o euros perdidos que no salgan de su calculadora.</li><li>Que cumplen o incumplen la ley: eso lo dice su asesor.</li></ul></div>"
                 "<div class='box'><h3>Objeciones frecuentes</h3><p class='sm'><b>«Ya tenemos quien nos lleva la web.»</b> Perfecto: el informe es para dárselo a esa persona; yo ayudo a priorizar.</p><p class='sm'><b>«No tenemos tiempo.»</b> Por eso el plan empieza por lo que lleva 1-4 horas.</p><p class='sm'><b>«¿Cuánto cuesta?»</b> El informe es gratis. El diagnóstico de un proceso en 10 días tiene precio cerrado.</p></div></div>")
        chk = [f"{x['title']}: {t}" for x in media for t, s, c in x["ev"] if c != "alta"]
        h.append("<div class='box' style='margin-top:14px'><h3>Verificar a mano antes de contactar</h3><ul class='sm' style='padding-left:18px;margin:6px 0 0'>" + ("".join(f"<li>{E(c)}</li>" for c in chk) or "<li>Nada pendiente.</li>") + "</ul></div>")
        h.append(f"<div class='box' style='margin-top:14px'><h3>Datos de contacto publicados</h3><p class='sm' style='margin:0'>Teléfonos: {E(', '.join(R.fmt_phone(x) for x in f['phones']) or '—')}<br>Correos: {E(', '.join(sorted(f['emails'])) or '—')}</p></div></div>")
    h.append(f"<footer>Informe elaborado por {E(author)}. Se ha hecho con información pública y la puntuación es una guía para priorizar, no una auditoría. No constituye asesoramiento legal.</footer></div></body></html>")
    return "".join(h)

def main():
    metas = {r["name"]: r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
    author = sys.argv[2] if len(sys.argv) > 2 else "Antonio Pradas"
    data, dpall, resp_all = R.load(), load_deep(), R.load_respuestas()
    nolei = {}
    for c, k, key, v in sqlite3.connect("scan.db").execute("SELECT clinic,kind,key,value FROM obs WHERE (kind='dato' AND key IN ('lectura_bloqueada','paginas_leidas','title')) OR (kind='render' AND key='omitido')"):
        if key == "lectura_bloqueada": nolei[c] = v
        elif key == "omitido": nolei.setdefault(c, "el robots.txt de la web no permite el análisis con navegador")
        elif key == "paginas_leidas" and v == "0": nolei.setdefault(c, "no se pudo leer ninguna página")
        elif key == "title" and re.search(r"one moment|just a moment|attention required|checking your browser|access denied|un momento", v, re.I): nolei.setdefault(c, f"la web mostró una verificación anti-bots («{v[:40]}») en lugar de la portada")
    for c in nolei: data.pop(c, None)
    F = {c: R.facts(rows) for c, rows in data.items()}; D = {c: R.derived(F[c], metas.get(c, {})) for c in F}
    P = {c: dpall[c] for c in F}
    loads = [D[c]["load"] for c in D if D[c]["load"]]; med = statistics.median(loads) if len(loads) >= 3 else None
    SC = {c: score2(F[c], D[c], P[c], metas.get(c, {})) for c in F}
    os.makedirs("reports/interno", exist_ok=True); os.makedirs("history", exist_ok=True)
    resumen, idx = {}, []
    SUP, REAL = OP.cargar_supuestos(), OP.cargar_datos(); CALCS = {}
    SUP_HASH = hashlib.sha256(open('supuestos.json', 'rb').read()).hexdigest()[:12]
    for c in F:
        meta = metas.get(c, {}); others = [P[o] for o in F if o != c]
        nres = [num(r1(F[o], "resenas_n", "google")) for o in F if o != c and num(r1(F[o], "resenas_n", "google")) is not None]
        gb = {"pesos": [num(r1(F[o], "peso_kb")) for o in F], "n_resenas": nres, "mediana_resenas": statistics.median(nres) if nres else None}
        fs = build(c, meta, F[c], D[c], P[c], resp_all.get(c, []), med, others, gb)
        cov = EV.cobertura(c); EV.aplicar_cobertura(fs, cov)
        ops = OP.evaluar([x for x in fs if x['conf'] == 'alta'], SUP, REAL.get(c), c, F[c]['date'], cov)
        total, A = SC[c]
        order = sorted((SC[o][0] for o in SC), reverse=True); ranks = (order.index(total) + 1, len(order))
        others_A = [SC[o][1] for o in SC if o != c]; strong = strengths(F[c], D[c], P[c], resp_all.get(c, []))
        CALCS[c] = dict(fecha=F[c]['date'], supuestos_version=SUP_HASH, datos_clinica=REAL.get(c), calculos=[dict(id=o['id'], estado=o['estado'], procedencia={k: ('derivada de datos de la clínica' if k in (REAL.get(c) or {}).get('_derivadas', []) else 'clínica' if k not in o['hipotesis'] and k not in OP.EFECTO else 'hipótesis') for k in OP.VARS[o['modelo']]}, registro=o['calculo']) for o in ops if o['calculo']])
        for internal, path in ((False, f"reports/{slug(c)}.html"), (True, f"reports/interno/{slug(c)}.html")):
            html_ = build_page(c, meta, F[c], D[c], P[c], total, A, fs, others_A, ranks, resp_all.get(c, []), internal, author, strong, ops, cov)
            if internal: html_ = html_.replace('../shots/', '../../shots/')
            open(path, "w", encoding="utf-8").write(html_)
        cli = [x for x in fs if x["conf"] == "alta"]
        os.makedirs("reports/comercial", exist_ok=True)
        top = [x for x in fs if x["conf"] == "alta"]
        head = ("La presencia digital es sólida; lo que queda son ajustes de detalle." if not top or top[0]["impact"] == "Bajo" else f"La mayor oportunidad: {top[0]['title'][0].lower() + top[0]['title'][1:]}.")
        open(f"reports/comercial/{slug(c)}.html", "w", encoding="utf-8").write(CO.pagina(c, meta, total, top, ops, author, head, cov))
        resumen[c] = {"slug": slug(c), "puntuacion": total, "areas": {a[0]: [None if a[2] is None else round(a[2], 1), round(a[1], 1)] for a in A},
                      "oportunidades": [{"titulo": x["title"], "porque": x["ev"][0][0], "impacto": x["impact"], "esfuerzo": x["effort"]} for x in sorted(cli, key=lambda x: x["id"] != "resp")],
                      "por_confirmar": [x["title"] for x in fs if x["conf"] != "alta"],
                      "cobertura": cov,
                      "potencial_mes": {"probable_tras_costes": OP.total(ops), "con_datos_reales": any(o["estado"] == "calculable" for o in ops), "solo_hipotesis": any(o["estado"] == "pendiente_datos" for o in ops)},
                      "economia": [{"id": o["id"], "faltan": o["faltan"], "clase": o["clase"], "estado": o["estado"], "probable_neto_mes": (o["calculo"]["escenarios"]["probable"]["neto_mensual"] if o["calculo"] else None), "hipotesis": bool(o["hipotesis"])} for o in ops], "telefono": meta.get("telefono_google", "")}
        idx.append(f"<tr><td>{E(c)}</td><td>{total}/100</td><td>{len(cli)} + {len(fs) - len(cli)} por confirmar</td><td><a href='{slug(c)}.html'>cliente</a> · <a href='{slug(c)}.pdf'>PDF</a> · <a href='interno/{slug(c)}.html'>interno</a></td></tr>")
        print("informe:", c, total, f"({len(cli)} confirmados, {len(fs) - len(cli)} por confirmar)")
    json.dump(CALCS, open("reports/calculos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(resumen, open("reports/resumen.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(nolei, open("reports/no-leidas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for c, mot in nolei.items():
        idx.append(f"<tr><td>{E(c)}</td><td colspan='3'><b>No analizada:</b> {E(mot)}. No se generan informes con datos incompletos.</td></tr>"); print("NO ANALIZADA:", c, "-", mot)
    open("reports/index.html", "w", encoding="utf-8").write("<!doctype html><meta charset='utf-8'><title>Informes</title><style>body{font:15px system-ui;max-width:860px;margin:2rem auto;padding:0 16px}td,th{padding:8px 12px;text-align:left;border-bottom:1px solid #ddd}</style><h1>Informes</h1><table><tr><th>Negocio</th><th>Puntuación</th><th>Hallazgos</th><th>Versiones</th></tr>" + "".join(idx) + "</table>")
    hoy = datetime.now().strftime("%Y-%m-%d"); prev = sorted(x for x in os.listdir("history") if x.endswith(".json") and x[:10] < hoy)
    snap = {n: {"puntuacion": v["puntuacion"], "oportunidades": [o["titulo"] for o in v["oportunidades"]]} for n, v in resumen.items()}
    json.dump(snap, open(f"history/{hoy}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if prev:
        old = json.load(open("history/" + prev[-1], encoding="utf-8")); ch = [f"# Cambios desde {prev[-1][:10]}\n"]
        for n, v in snap.items():
            o = old.get(n)
            if not o: ch.append(f"- {n}: nuevo ({v['puntuacion']}/100)"); continue
            nu = [t for t in v["oportunidades"] if t not in o["oportunidades"]]; re_ = [t for t in o["oportunidades"] if t not in v["oportunidades"]]
            if v["puntuacion"] != o["puntuacion"] or nu or re_: ch.append(f"- {n}: {o['puntuacion']} -> {v['puntuacion']}" + (f"; nuevas: {', '.join(nu)}" if nu else "") + (f"; resueltas: {', '.join(re_)}" if re_ else ""))
        if len(ch) == 1: ch.append("- Sin cambios.")
        open("reports/cambios.md", "w", encoding="utf-8").write("\n".join(ch) + "\n")

if __name__ == "__main__":
    main()
