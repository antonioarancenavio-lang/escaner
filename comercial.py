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

def _top(ops, fs):
    return sorted(ops, key=lambda o: -o.get("prioridad", 0))

def pagina(name, meta, score, fs, ops, author, headline, cov=None):
    ops = _top(ops, fs); calc = [o for o in ops if o["calculo"] and o["estado"] == "calculable"]
    pend = [o for o in ops if o["estado"] == "pendiente_datos"]
    faltan = sorted({x for o in pend for x in o["faltan"]})
    if calc:
        t = OP.total(ops)
        concl = f"Con los datos que nos habéis facilitado, el margen adicional estimado (escenario probable, sin duplicar solapes) es de <b>{eur(t)} al mes</b> tras los costes de la solución. Es una estimación, no una pérdida demostrada."
    elif pend:
        concl = "Hemos detectado oportunidades de captación y atención al paciente. Para convertirlas en cifras necesitamos tres o cuatro datos de la clínica (los listamos en la página 3); sin ellos no damos importes."
    else:
        concl = "Los hallazgos son mejoras de detalle con efecto indirecto. No forzamos una cifra económica: lo primero sería medir cuántas consultas llegan y cuántas se convierten en cita."
    h = [f"<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Informe comercial · {E(name)}</title><style>{CSS}</style><body>"]
    # P1
    h.append(f"<div class='page'><div class='score'>{score}<small>/100</small></div><div class='kick'>Informe de oportunidades · resumen ejecutivo</div><h1>{E(name)}</h1><p class='mut'>{E(headline)}</p><div style='clear:both'></div>")
    h.append("<h2>Diagnóstico general</h2><p>La puntuación mide presencia digital y atención al paciente a partir de información pública (web, Google y pruebas de respuesta). No mide la calidad clínica.</p>")
    if cov: h.append(f"<div class='box soft sm'><b>Cobertura del análisis: {E(cov['nivel'])}.</b> {E(cov['aviso'])} Páginas leídas: {cov['leidas']} de {cov['detectadas']} detectadas.</div>")
    h.append("<h2>Principales oportunidades</h2>")
    for i, o in enumerate(ops[:3], 1):
        h.append(f"<div class='box'><span class='num'>{i}</span><b>{E(o['nombre'])}</b><div class='sm mut' style='margin-top:3px'>{E(o['evidencia'][0])}</div><div style='margin-top:5px'><span class='tag'>{E(OP_ESTADO[o['estado']])}</span></div></div>")
    if len(ops) > 3: h.append(f"<p class='sm mut'>Hay {len(ops) - 3} mejoras más en el informe técnico anexo.</p>")
    if not ops: h.append("<p class='mut'>Sin oportunidades relevantes con los datos disponibles.</p>")
    h.append(f"<h2>Conclusión ejecutiva</h2><div class='box soft'>{concl}</div><footer>Elaborado por {E(author)} · Información pública · No es asesoramiento legal ni una auditoría</footer></div>")
    # P2
    h.append("<div class='page'><div class='kick'>Página 2</div><h1>Oportunidades económicas</h1><p class='sm mut'>Distinguimos lo medido, lo recuperable y el potencial de crecimiento. Ninguna cifra de este informe es una pérdida demostrada.</p>")
    for o in ops[:3]:
        det = f"<tr><td class='mut' style='width:34%'>Qué hemos detectado</td><td>{E(o['evidencia'][0])} <span class='mut'>(Fuente: {E(_dom(o['fuentes']))})</span></td></tr><tr><td class='mut'>Por qué puede afectar al negocio</td><td>{E(o['problema'])}</td></tr>"
        if o["estado"] == "calculable":
            e = o["calculo"]["escenarios"]
            imp = f"Entre {eur(e['conservador']['neto_mensual'])} y {eur(e['optimista']['neto_mensual'])} al mes tras costes (probable: {eur(e['probable']['neto_mensual'])}). Fórmula: {E(o['calculo']['formula'])}."
        elif o["estado"] == "pendiente_datos": imp = "Puede ser relevante, pero aún no se puede cuantificar con seguridad."
        elif o["estado"] == "indirecto": imp = "Efecto indirecto en la captación; no cuantificable por ahora."
        else: imp = "Sin impacto económico cuantificable por el momento."
        falta = "; ".join(o["faltan"]) if o["faltan"] else ("Datos de consultas y citas de la clínica." if o["estado"] != "calculable" else "Nada: se ha calculado con vuestros datos.")
        h.append(f"<div class='box'><h3>{E(o['nombre'])} <span class='tag'>Clase {o['clase']}</span><span class='tag'>{E(OP_ESTADO[o['estado']])}</span></h3><table>{det}<tr><td class='mut'>Qué impacto podría tener</td><td>{imp}</td></tr><tr><td class='mut'>Qué falta para confirmarlo</td><td>{E(falta)}</td></tr></table></div>")
    h.append("<footer>Clase B: oportunidad recuperable. Clase C: potencial de crecimiento. La clase A (pérdida demostrada) solo puede confirmarse con datos documentados de la clínica.</footer></div>")
    # P3
    h.append("<div class='page'><div class='kick'>Página 3</div><h1>Plan de mejora</h1>")
    vistas = []
    h.append("<table><tr><th>#</th><th>Solución</th><th>Prioridad</th><th>Coste estimado</th><th>Beneficio potencial</th></tr>")
    for i, o in enumerate(ops[:4], 1):
        s = SO.para(o); fx = next((x for x in fs if x["id"] == o["id"]), None)
        pr = fx["impact"] if fx else "—"
        coste = (f"{eur(s['coste_implantacion'])} + {eur(s['coste_mensual'])}/mes" if s["coste_implantacion"] else "A presupuestar") if o["modelo"] else "A presupuestar"
        ben = (f"{eur(o['calculo']['escenarios']['probable']['neto_mensual'])}/mes (probable)" if o["estado"] == "calculable" else "Pendiente de datos" if o["estado"] == "pendiente_datos" else "Indirecto")
        h.append(f"<tr><td>{i}</td><td><b>{E(s['nombre'])}</b><div class='sm mut'>{E(o['nombre'])}</div></td><td>{E(pr)}<div class='sm mut'>{E(o['motivo_prioridad'])}</div></td><td>{coste}</td><td>{ben}</td></tr>")
        vistas.append(s)
    h.append("</table><p class='sm mut'>Los costes son estimaciones a presupuestar tras el diagnóstico, no precios cerrados.</p>")
    únicas = list({s["nombre"]: s for s in vistas}.values())[:1]
    for s in únicas:
        h.append(f"<div class='box'><h3>{E(s['nombre'])}</h3><p class='sm'>{E(s['objetivo'])} <span class='mut'>Tiempo: {E(s['tiempo'])}.</span></p><p class='sm mut'><b>Cómo funciona:</b> {E(' '.join(s['funcionamiento'][:3]))}</p><p class='sm mut'><b>Cómo mediremos el éxito:</b> {E(', '.join(s['indicadores'][:3]))}. <b>Riesgo a vigilar:</b> {E(s['riesgos'][0])}</p></div>")
    h.append("<h2>Próximos pasos</h2><ol class='sm'><li><b>Diagnóstico de 10 días</b> de un proceso (por ejemplo, la atención a consultas) con vuestros datos.</li><li><b>Propuesta cerrada</b> con costes y plazos, para vuestra aprobación. Nada se pone en marcha sin ella.</li><li><b>Implantación y medición</b> comparando la situación inicial con el resultado, indicando otros factores que hayan podido influir.</li></ol>")
    if faltan: h.append("<div class='box soft'><h3>Para cuantificar necesitamos de vosotros</h3><ul class='sm' style='margin:4px 0 0;padding-left:18px'>" + "".join(f"<li>{E(x[0].upper()+x[1:])}</li>" for x in faltan) + "</ul></div>")
    h.append(f"<footer>Elaborado por {E(author)}. Las comunicaciones a pacientes las envía siempre la clínica y respetan su consentimiento.</footer></div></body></html>")
    return "".join(h)

OP_ESTADO = {"calculable": "Cuantificado con datos de la clínica", "pendiente_datos": "Pendiente de datos", "indirecto": "Impacto indirecto", "sin_cuantificar": "Sin cifra por ahora"}
