"""Informe comercial de 3 páginas orientado a la dirección de la clínica (el técnico queda como anexo)."""
import html, oportunidades as OP, soluciones as SO
E = html.escape
IMP = {"Alto": 3, "Medio": 2, "Bajo": 1}

def eur(x): return f"{x:,.0f}".replace(",", ".") + " €"

CSS = """:root{--ink:#14213d;--mut:#5b6678;--line:#dde3ec;--soft:#f3f6fb;--acc:#1f4fd8}
*{box-sizing:border-box}body{font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);margin:0;background:#e9edf3}
.page{width:210mm;min-height:297mm;margin:12px auto;background:#fff;padding:16mm 16mm 12mm;page-break-after:always;position:relative}
h1{font-size:26px;margin:4px 0 6px}h2{font-size:17px;margin:18px 0 8px;border-bottom:2px solid var(--acc);padding-bottom:4px}h3{font-size:14px;margin:0 0 4px}
.kick{color:var(--acc);font-weight:700;letter-spacing:.06em;text-transform:uppercase;font-size:11px}.mut{color:var(--mut)}.sm{font-size:12.5px}
.box{border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:0 0 10px;break-inside:avoid}.soft{background:var(--soft)}
.score{float:right;text-align:center;border:3px solid var(--acc);border-radius:50%;width:86px;height:86px;font-size:28px;font-weight:800;line-height:80px}
.score small{display:block;font-size:10px;line-height:1;margin-top:-22px;color:var(--mut);font-weight:600}
table{width:100%;border-collapse:collapse;font-size:12.5px}td,th{padding:5px 8px;border-bottom:1px solid var(--line);text-align:left}
.tag{display:inline-block;border-radius:99px;padding:1px 9px;font-size:11px;font-weight:700;background:var(--soft);border:1px solid var(--line);margin-right:4px}
.num{display:inline-block;width:22px;height:22px;border-radius:50%;background:var(--acc);color:#fff;text-align:center;font-weight:700;margin-right:6px}
footer{position:absolute;left:16mm;right:16mm;bottom:8mm;font-size:10.5px;color:var(--mut)}
@media print{body{background:#fff}.page{margin:0;width:auto;min-height:0;height:277mm;overflow:hidden}}@page{size:A4;margin:10mm}"""

def _dom(fu):
    import re
    d = sorted({re.sub(r'^https?://(www\.)?', '', u).split('/')[0] for u in fu if u})
    return ', '.join(d[:2]) or 'web de la clínica'

def _cut(t, n):
    t = str(t)
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'

def _top(ops, fs):
    return sorted(ops, key=lambda o: -o.get("prioridad", 0))

DATOS_BASE = ["consultas recibidas al mes (llamadas, WhatsApp y formularios)", "consultas que no reciben respuesta o seguimiento", "citas reservadas y tratamientos aceptados", "margen medio por tratamiento (no facturación)"]
TIPO = {"observada": "Observado", "aportada": "Aportado por la clínica", "externa": "Fuente externa", "inferencia": "Inferencia", "hipotesis": "Hipótesis"}
CLASE = {"B": "Oportunidad recuperable", "C": "Potencial / indirecto"}

def pagina(name, meta, score, fs, ops, author, headline, cov=None):
    """Siete apartados: 1 Resumen ejecutivo, 2 Oportunidades, 3 Evidencias, 4 Impacto potencial, 5 Datos que faltan, 6 Soluciones, 7 Próximo paso."""
    ops = _top(ops, fs); top = ops[:3]
    calc = [o for o in ops if o["calculo"] and o["estado"] == "calculable"]
    pend = [o for o in ops if o["estado"] == "pendiente_datos"]
    faltan = sorted({x for o in pend for x in o["faltan"]})
    fecha = next((o.get("fecha_observacion") for o in ops if o.get("fecha_observacion")), "")
    if calc:
        concl = f"Con los datos facilitados, el margen adicional estimado (escenario probable, sin duplicar solapes) es de <b>{eur(OP.total(ops))} al mes</b> tras los costes de la solución. Es una estimación, no una pérdida demostrada."
    elif pend:
        concl = "Hay oportunidades en la captación y atención de consultas que pueden ser relevantes, pero con información pública no se pueden cuantificar. <b>Proponemos un diagnóstico económico</b> con vuestros datos antes de hablar de importes."
    else:
        concl = "Los hallazgos son mejoras de detalle con efecto indirecto. No forzamos una cifra económica: lo primero sería medir cuántas consultas llegan y cuántas acaban en cita."
    h = [f"<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Informe comercial · {E(name)}</title><style>{CSS}</style><body>"]
    # ---- Página 1
    h.append(f"<div class='page'><div class='score'>{score}<small>/100</small></div><div class='kick'>Informe de oportunidades</div><h1>{E(name)}</h1><p class='mut'>{E(headline)}</p><div style='clear:both'></div>")
    if cov: h.append(f"<div class='box soft sm'><b>Cobertura del análisis: {E(cov['nivel'])}.</b> {E(cov['aviso'])} Páginas leídas: {cov['leidas']} de {cov['detectadas']} detectadas.</div>")
    h.append("<h2>1. Resumen ejecutivo</h2><p>La puntuación refleja presencia digital y atención al paciente según información pública (web, Google y pruebas de respuesta). No valora la calidad clínica. Es una fotografía a la fecha indicada, no una auditoría completa.</p>")
    h.append(f"<div class='box soft'><b>Conclusión.</b> {concl}</div><h2>2. Oportunidades detectadas</h2>")
    for i, o in enumerate(top, 1):
        h.append(f"<div class='box'><span class='num'>{i}</span><b>{E(o['nombre'])}</b> <span class='tag'>{E(o['categoria'])}</span><div class='sm mut' style='margin-top:3px'>{E(_cut(o['problema'], 130))}</div><div style='margin-top:5px'>{"<span class='tag'>" + E(CLASE[o['clase']]) + "</span>" if o['clase'] == 'B' else ""}<span class='tag'>{E(OP_ESTADO[o['estado']])}</span></div></div>")
    if len(ops) > 3: h.append(f"<p class='sm mut'>Otras {len(ops) - 3} mejoras menores figuran en el informe técnico anexo.</p>")
    if not ops: h.append("<p class='mut'>Sin oportunidades relevantes con los datos disponibles.</p>")
    h.append(f"<footer>Elaborado por {E(author)}{' · Datos observados el ' + E(fecha) if fecha else ''} · Información pública · No es asesoramiento legal ni una auditoría</footer></div>")
    # ---- Página 2
    h.append("<div class='page'><div class='kick'>Evidencias e impacto</div><h1>Qué hemos visto y qué podría suponer</h1>")
    h.append("<h2>3. Evidencias</h2><table><tr><th>Oportunidad</th><th>Evidencia</th><th>Tipo</th><th>Fuente</th><th>Confianza</th></tr>")
    filas = 0
    for i, o in enumerate(top, 1):
        for ev in o["evidencias"][:(2 if len(top) < 3 else 1)]:
            if filas >= 5: break
            filas += 1
            h.append(f"<tr><td>{i}</td><td>{E(_cut(ev['texto'], 95))}</td><td class='sm'>{E(TIPO[ev['tipo']])}</td><td class='sm'>{E(_dom([ev['fuente']]))}</td><td>{E(ev['conf'])}</td></tr>")
    h.append("</table><p class='sm mut'>Un botón, un formulario o una herramienta de analítica detectados no demuestran que funcionen ni que midan bien; lo indicamos como «por confirmar» cuando corresponde.</p>")
    h.append("<h2>4. Impacto potencial</h2>")
    h.append("<table><tr><th>#</th><th>Clasificación</th><th>Impacto</th></tr>")
    for i, o in enumerate(top, 1):
        if o["estado"] == "calculable":
            e = o["calculo"]["escenarios"]
            imp = f"Entre {eur(e['conservador']['neto_mensual'])} y {eur(e['optimista']['neto_mensual'])} al mes tras costes (probable: {eur(e['probable']['neto_mensual'])}). Margen de contribución; cálculo con vuestros datos."
        elif o["estado"] == "pendiente_datos": imp = "Posible, pero <b>sin datos no se puede cuantificar</b> (no mostramos importes inventados)."
        elif o["estado"] == "indirecto": imp = "Efecto indirecto en la captación; sin conversión económica calculable por ahora."
        else: imp = "Sin impacto económico cuantificable por el momento."
        h.append(f"<tr><td>{i}</td><td class='sm'>{E(CLASE[o['clase']])}</td><td class='sm'>{imp}</td></tr>")
    h.append("</table>")
    if not calc and (pend or ops): h.append("<div class='box soft sm' style='margin-top:8px'><b>Oportunidad de diagnóstico económico.</b> Con pocos datos de la clínica podemos calcular tres escenarios (prudente, probable y optimista), con fórmulas y variables visibles.</div>")
    h.append("<h2>5. Datos que faltan</h2>")
    h.append("<ul class='sm' style='margin:0;padding-left:18px'>" + ("".join(f"<li>{E(x[0].upper() + x[1:])}</li>" for x in (faltan or (DATOS_BASE if not calc else []))) or "<li>Ninguno esencial: el cálculo se ha hecho con vuestros datos.</li>") + "</ul><p class='sm mut'>Solo cifras mensuales agregadas, nunca datos de pacientes. Las preparamos en una hoja de una página.</p>")
    h.append("<footer>B: recuperable. C: potencial o indirecto. La pérdida demostrada solo se confirma con datos documentados de la clínica.</footer></div>")
    # ---- Página 3
    h.append("<div class='page'><div class='kick'>Plan</div><h1>Qué proponemos</h1><h2>6. Soluciones recomendadas</h2>")
    h.append("<table><tr><th>#</th><th>Solución</th><th>Prioridad (y por qué)</th><th>Coste estimado</th><th>Beneficio potencial</th></tr>")
    grupos = {}
    for o in ops[:6]:
        grupos.setdefault(SO.para(o)["nombre"], []).append(o)
    vistas = []
    for i, (nom, os_) in enumerate(list(grupos.items())[:3], 1):
        s_ = SO.para(os_[0]); mejor = max(os_, key=lambda o: o["prioridad"])
        coste = (f"{eur(s_['coste_implantacion'])} + {eur(s_['coste_mensual'])}/mes" if s_["coste_implantacion"] else "A presupuestar")
        calc_ = [o for o in os_ if o["estado"] == "calculable"]
        ben = (f"{eur(max(o['calculo']['escenarios']['probable']['neto_mensual'] for o in calc_))}/mes (probable)" if calc_ else "Pendiente de datos" if any(o["estado"] == "pendiente_datos" for o in os_) else "Indirecto")
        quehace = "; ".join(o["nombre"] for o in os_[:3])
        h.append(f"<tr><td>{i}</td><td><b>{E(nom)}</b><div class='sm mut'>{E(quehace)}</div></td><td class='sm'>{E(mejor['motivo_prioridad'].capitalize())}</td><td class='sm'>{coste}</td><td class='sm'>{ben}</td></tr>")
        vistas.append(s_)
    h.append("</table><p class='sm mut'>Costes orientativos, a presupuestar tras el diagnóstico. No prometemos pacientes adicionales: el resultado se mide antes y después.</p>")
    for s_ in (list({x["nombre"]: x for x in vistas}.values())[:1] if len(vistas) <= 2 else []):
        h.append(f"<div class='box'><h3>{E(s_['nombre'])}</h3><p class='sm'>{E(s_['objetivo'])} <span class='mut'>Plazo: {E(s_['tiempo'])}.</span></p><p class='sm mut'><b>Cómo mediremos el éxito:</b> {E(', '.join(s_['indicadores'][:3]))}. <b>Riesgo a vigilar:</b> {E(s_['riesgos'][0])}</p></div>")
    h.append("<h2>7. Próximo paso</h2><div class='box soft'><b>Diagnóstico económico de un proceso en 10 días</b> (por ejemplo, la atención a consultas), con vuestros datos agregados.</div><ol class='sm'><li>Nos facilitáis los datos de la hoja (30 minutos).</li><li>Os entregamos el cálculo con escenarios, fórmulas y una propuesta cerrada con costes y plazos.</li><li>Si la aprobáis, implantamos y medimos contra la situación inicial. Nada se pone en marcha sin vuestra aprobación.</li></ol>")
    h.append(f"<footer>Elaborado por {E(author)}. Las comunicaciones a pacientes las envía siempre la clínica y respetan su consentimiento.</footer></div></body></html>")
    return "".join(h)

OP_ESTADO = {"calculable": "Cuantificado con datos de la clínica", "pendiente_datos": "Pendiente de datos", "indirecto": "Impacto indirecto", "sin_cuantificar": "Sin cifra por ahora"}
