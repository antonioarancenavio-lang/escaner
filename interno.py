"""Anexo interno de negocio para el informe interno: hipótesis, fórmulas, datos pendientes, soluciones, costes, riesgos, plan y métricas."""
import html, oportunidades as OP, soluciones as SO, implantacion as IM
E = html.escape
def eur(x): return f"{x:,.0f}".replace(",", ".") + " €"

def _t(rows, head):
    return "<table><tr>" + "".join(f"<th>{E(x)}</th>" for x in head) + "</tr>" + "".join("<tr>" + "".join(f"<td class='sm'>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"

def seccion(ops, cov, nombre):
    if not ops: return "<p class='mut'>Sin oportunidades con evidencia alta. No hay nada que implantar todavía.</p>"
    h = ["<h3>Oportunidades (registro)</h3>", _t([[E(o["identificador"]), E(o["categoria"]), o["clase"], E(o["estado_validacion"]), E(o["confianza"]), E((cov or {}).get("nivel", "—")), E(o.get("fecha_observacion") or "—"), f"{o['prioridad']:.2f}"] for o in ops],
            ["Id", "Categoría", "Clase", "Validación", "Confianza", "Cobertura", "Observado", "Prioridad"])]
    cal = [o for o in ops if o["calculo"]]
    if cal:
        h.append("<h3 style='margin-top:14px'>Fórmulas, variables e hipótesis</h3>")
        for o in cal:
            c = o["calculo"]; e = c["escenarios"]["probable"]
            h.append(f"<div class='box'><b>{E(o['nombre'])}</b> <span class='mut'>(fórmulas v{c['version_formulas']})</span><div class='sm mut'>{E(c['formula'])}</div><ul class='sm' style='margin:4px 0;padding-left:18px'>" + "".join(
                f"<li><b>{E(OP.PIDE[k])}</b>: " + (f"{e['variables'][k]:g}" if not isinstance(c['entradas']['variables'][k], dict) else "escenarios " + ", ".join(f"{n} {c['entradas']['variables'][k][n]:g}" for n in ('conservador', 'probable', 'optimista'))) + f" — {'hipótesis: ' + E(o['hipotesis'][k]) if k in o['hipotesis'] else 'efecto esperado, se mide después: ' + E(o['efecto'][k]) if k in o.get('efecto', {}) else 'dato de la clínica'}</li>" for k in OP.VARS[o["modelo"]]) + "</ul>"
                f"<div class='sm'>Probable: {eur(e['margen_mensual'])}/mes bruto, {eur(e['neto_mensual'])}/mes tras costes ({eur(e['coste_inicial'])} inicial + {eur(e['coste_mensual'])}/mes).{' Costes en estimación.' if o['costes_son_hipotesis'] else ''}</div></div>")
    pend = [o for o in ops if o["datos_necesarios"]]
    if pend: h.append("<h3 style='margin-top:14px'>Datos pendientes de la clínica</h3><ul class='sm' style='padding-left:18px'>" + "".join(f"<li><b>{E(o['nombre'])}</b>: {E('; '.join(o['datos_necesarios']))}</li>" for o in pend) + "</ul>")
    sols = {}
    for o in ops: sols.setdefault(SO.para(o)["nombre"], (SO.para(o), []))[1].append(o)
    h.append("<h3 style='margin-top:14px'>Soluciones posibles, costes y riesgos</h3>")
    for nom, (s, os_) in sols.items():
        coste = f"{eur(s['coste_implantacion'])} + {eur(s['coste_mensual'])}/mes (estimación)" if s["coste_implantacion"] else "A presupuestar"
        h.append(f"<div class='box'><b>{E(nom)}</b> <span class='mut'>· resuelve: {E('; '.join(o['nombre'] for o in os_[:3]))}</span><div class='sm'>{E(s['problema'])}</div><div class='sm mut'>Tecnología: {E(s['tecnologia'])} Integraciones: {E(s['integraciones'])} Coste: {coste}. Plazo: {E(s['tiempo'])}.</div><div class='sm'><b>Riesgos:</b> {E(' '.join(s['riesgos']))}</div></div>")
    h.append("<h3 style='margin-top:14px'>Plan de implantación (si la clínica aprueba)</h3><ol class='sm'>")
    h.append("<li><b>Diagnóstico de 10 días</b> con datos agregados de la clínica (solicitud de datos). Salida: cálculo con escenarios y propuesta cerrada.</li>")
    h.append(f"<li><b>Aprobación</b> por escrito con alcance y presupuesto (estado «{IM.ESTADOS[4]}»). Hasta entonces no se toca nada.</li>")
    for nom, (s, _) in list(sols.items())[:2]:
        h.append(f"<li><b>{E(nom)}</b> ({E(s['tiempo'])}): {E(' '.join(s['funcionamiento'][:2]))}</li>")
    h.append("<li><b>Autorizaciones explícitas</b> para cada acción externa (mensajes a pacientes, acceso a sistemas). Las comunicaciones las envía la clínica.</li><li><b>Pruebas</b> con datos reales y <b>puesta en marcha</b>; seguimiento mensual.</li></ol>")
    h.append("<h3>Métricas y línea base</h3><ul class='sm' style='padding-left:18px'>" + "".join(f"<li>{E(x)}</li>" for x in sorted({i for s, _ in sols.values() for i in s["indicadores"]})) + "</ul><p class='sm mut'>Línea base: tres meses previos con datos agregados de agenda o registro. Tras la puesta en marcha se comparan al menos dos meses y se listan otros factores que hayan podido influir antes de atribuir el cambio.</p>")
    h.append("<h3>Riesgos del proyecto</h3><ul class='sm' style='padding-left:18px'><li>La evidencia es pública: no demuestra consultas perdidas ni el funcionamiento real de formularios o reserva.</li><li>Los porcentajes de recuperación y conversión son hipótesis hasta tener datos de la clínica.</li><li>Tratamiento de datos de pacientes: solo agregados; RGPD y LSSI en cualquier comunicación.</li><li>El efecto de la mejora puede confundirse con estacionalidad o campañas.</li></ul>")
    return "".join(h)
