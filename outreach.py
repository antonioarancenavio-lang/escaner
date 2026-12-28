#!/usr/bin/env python3
"""Genera, para cada clínica, el guion de llamada y el mensaje de formulario con SU hallazgo principal.
No envía nada: tú decides cuándo y por qué canal (llamada o formulario; evita el correo masivo, LSSI).
Uso: python outreach.py [nombre]   (después de report.py)
"""
import json, sys
nombre = sys.argv[1] if len(sys.argv) > 1 else "Antonio Pradas"
R = json.load(open("reports/resumen.json", encoding="utf-8"))
orden = sorted(R.items(), key=lambda kv: kv[1]["puntuacion"])
out = ["# Orden de contacto (de más a menos margen de mejora)\n"]
def fuerte(v): return any(x["impacto"] in ("Alto", "Medio") for x in v["oportunidades"])
for n, v in orden:
    k = len(v["oportunidades"])
    out.append(f"- {n}: {v['puntuacion']}/100, {k} {'oportunidad' if k == 1 else 'oportunidades'} confirmada{'' if k == 1 else 's'}; gancho {'fuerte' if fuerte(v) else 'débil (solo ajustes de detalle: haz antes la prueba de respuesta)'}")
import os
if os.path.exists("reports/no-leidas.json"):
    nl = json.load(open("reports/no-leidas.json", encoding="utf-8"))
    if nl:
        out.append("\n## No analizadas (sin informe)\n")
        out += [f"- {n}: {m}. Se respeta: no se evita ninguna protección. Opciones: mirarla a mano o pedir permiso a la clínica." for n, m in nl.items()]
open("reports/orden-contacto.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
for n, v in R.items():
    op = next((x for x in v["oportunidades"] if x["impacto"] != "Bajo"), None)
    gancho = (op['porque'][0].lower() + op['porque'][1:].rstrip('.') if op else "no he detectado fallos graves en su presencia digital")
    t = f"""CLÍNICA: {n}   (puntuación {v['puntuacion']}/100)
{'GANCHO DÉBIL: no hay hallazgo confirmado de impacto medio o alto. No llames todavía; haz primero la prueba de respuesta.' if not op else ''}
REVISAR el informe reports/{v['slug']}.pdf antes de contactar. Datos de confianza media/baja: no los uses como argumento.

--- LLAMADA (30-40 s) ---
"Buenas, soy {nombre}, de Murcia. He analizado cómo atienden las clínicas dentales a los pacientes nuevos y de la vuestra me ha llamado la atención una cosa: {gancho}. Tengo un resumen de una página, gratis y sin compromiso. ¿Con quién puedo hablar y a qué correo se lo envío?"

--- FORMULARIO WEB ---
"Hola, soy {nombre}. He analizado de forma pública la atención digital de las clínicas dentales de Murcia. En la vuestra he visto una oportunidad concreta ({op['titulo'].lower() if op else 'revisión general'}). Tengo un informe con 3 mejoras, gratis y sin compromiso. ¿A quién se lo puedo enviar? Gracias."

--- SI DICEN QUE SÍ ---
Enviar el PDF y proponer: "¿Lo vemos 20 minutos esta semana?" Segundo paso: diagnóstico de un proceso en 10 días.
"""
    open(f"reports/{v['slug']}-contacto.txt", "w", encoding="utf-8").write(t)
    print("contacto:", f"reports/{v['slug']}-contacto.txt")
