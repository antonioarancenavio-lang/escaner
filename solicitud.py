#!/usr/bin/env python3
"""reports/solicitud-datos/<slug>.html: hoja de una página para pedir a la clínica los datos que faltan.
Solo cifras mensuales agregadas; nunca datos de pacientes. Uso: python solicitud.py [Tu nombre]"""
import html, json, os, sys
E = html.escape
CAMPOS = [("consultas_recibidas", "Consultas recibidas al mes (llamadas, WhatsApp, formularios)", "Base de todo cálculo"),
          ("consultas_fuera_horario", "De ellas, recibidas fuera del horario de la clínica", "Atención fuera de horario"),
          ("consultas_sin_respuesta", "Consultas que no obtuvieron respuesta", "Atención y tiempo de respuesta"),
          ("consultas_sin_seguimiento", "Consultas que no recibieron seguimiento", "Recuperación de consultas"),
          ("citas_reservadas", "Citas reservadas", "Conversión de consulta a cita"),
          ("citas_realizadas", "Citas realizadas", "Conversión de consulta a cita"),
          ("tratamientos_aceptados", "Tratamientos aceptados", "Conversión a tratamiento"),
          ("margen", "Margen de contribución medio por tratamiento (€, no facturación)", "Valor económico"),
          ("coste_mensual", "Coste actual de atención o de automatización al mes (€), si lo hay", "Coste de la solución")]

def pagina(nombre, autor, faltan=None):
    filas = "".join(f"<tr><td>{E(t)}</td><td class='m'>{E(p)}</td><td class='b'></td></tr>" for _, t, p in CAMPOS)
    extra = f"<p class='sm'><b>Lo que echamos en falta en su caso:</b> {E('; '.join(faltan))}.</p>" if faltan else ""
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Solicitud de datos · {E(nombre)}</title>
<style>body{{font:14px/1.5 system-ui,sans-serif;color:#14213d;max-width:190mm;margin:0 auto;padding:12mm}}h1{{font-size:22px;margin:0 0 4px}}.m{{color:#5b6678;font-size:12.5px}}.sm{{font-size:13px}}
table{{width:100%;border-collapse:collapse;margin:10px 0}}td,th{{border:1px solid #dde3ec;padding:7px 9px;text-align:left}}.b{{width:22%}}.box{{background:#f3f6fb;border-radius:10px;padding:10px 14px;margin:10px 0}}@page{{size:A4;margin:10mm}}</style>
<h1>Datos para cuantificar las oportunidades</h1><p class="m">{E(nombre)} · preparado por {E(autor)}</p>
<p>Para calcular con cifras reales (y no con suposiciones) cuánto podría aportar cada mejora, necesitamos unos pocos datos <b>mensuales y agregados</b>. Si prefieres, una media de los últimos 3 meses.</p>
{extra}<table><tr><th>Dato</th><th>Para qué</th><th>Valor</th></tr>{filas}</table>
<div class="box sm"><b>Privacidad.</b> No necesitamos nombres, historiales clínicos ni datos identificables de pacientes: solo totales. Se usarán únicamente para este análisis y puedes pedir su eliminación en cualquier momento. Si algún dato no lo tenéis, dejadlo en blanco: no lo inventamos.</div>
<p class="sm"><b>Qué haremos con ellos:</b> calcular tres escenarios (prudente, probable, optimista) con vuestras cifras, mostrar las fórmulas y variables y proponer, si compensa, un diagnóstico de 10 días de un proceso. Nada se pone en marcha sin vuestra aprobación.</p></html>"""

def main():
    autor = sys.argv[1] if len(sys.argv) > 1 else "Antonio Pradas"
    R = json.load(open("reports/resumen.json", encoding="utf-8")) if os.path.exists("reports/resumen.json") else {}
    os.makedirs("reports/solicitud-datos", exist_ok=True)
    for n, v in R.items():
        faltan = sorted({x for o in v.get("economia", []) for x in o.get("faltan", [])})
        open(f"reports/solicitud-datos/{v['slug']}.html", "w", encoding="utf-8").write(pagina(n, autor, faltan)); print("solicitud:", n)

if __name__ == "__main__":
    main()
