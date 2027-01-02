"""Convierte hallazgos del escáner en oportunidades económicas (sin inventar cifras).

Clases: A pérdida demostrada (solo con datos documentados de la clínica; este módulo no la asigna),
B oportunidad recuperable, C potencial de crecimiento.
Estado del impacto: calculable | pendiente_datos | indirecto | sin_cuantificar.
"""
import csv, json, os, econ, evidencia as EV

MAPA = {  # id de hallazgo -> (modelo, grupo, clase) ; None = sin modelo
    "resp": ("recuperar_consultas", "seguimiento", "B"),
    "ooh": ("recuperar_consultas", "seguimiento", "B"),
    "cita": ("mejorar_captacion", "captacion_web", "B"),
    "agenda": ("mejorar_captacion", "captacion_web", "B"),
    "clic": ("mejorar_captacion", "captacion_web", "B"),
    "formlargo": ("mejorar_captacion", "captacion_web", "B"),
    "pantallazo": ("mejorar_captacion", "captacion_web", "B"),
}
INDIRECTO = {"perf", "carga", "peso", "campo", "resenas", "titulo", "meta", "schema", "nap", "trat", "en", "conf", "medicion", "noindex"}
VARS = {"recuperar_consultas": ("consultas_sin_seguimiento", "pct_recuperable", "conversion", "margen"),
        "mejorar_captacion": ("solicitudes_mes", "incremento", "conversion", "margen")}
EFECTO = ("pct_recuperable", "incremento")  # efecto esperado: se mide después, siempre en escenarios
PIDE = {"consultas_sin_seguimiento": "consultas al mes sin seguimiento", "solicitudes_mes": "solicitudes web al mes",
        "conversion": "% de contactos que acaban aceptando tratamiento", "margen": "margen medio por tratamiento (€)",
        "pct_recuperable": "% recuperable", "incremento": "incremento esperado de solicitudes"}

CAT_CONSULTAS = {"resp", "ooh", "cita", "agenda", "clic", "formlargo", "pantallazo", "medicion"}
def categoria(fid):
    return ("Captación, atención y conversión de consultas" if fid in CAT_CONSULTAS else "Visibilidad local y reputación" if fid in {"resenas", "titulo", "nap", "schema", "en", "trat"} else "Experiencia y salud técnica de la web")

def cargar_supuestos(path="supuestos.json"):
    return json.load(open(path, encoding="utf-8"))

def cargar_datos(path="datos_clinica.csv"):
    """Datos reales aportados por la clínica. Columnas: clinica, consultas_sin_seguimiento, solicitudes_mes, conversion_pct, margen, coste_inicial, coste_mensual."""
    out = {}
    if not os.path.exists(path): return out
    for r in csv.DictReader(open(path, encoding="utf-8")):
        n = (r.get("clinica") or "").strip()
        if not n: continue
        d = {}
        for k in ("consultas_sin_seguimiento", "solicitudes_mes", "margen", "coste_inicial", "coste_mensual", "consultas_recibidas", "consultas_fuera_horario",
                  "consultas_sin_respuesta", "citas_reservadas", "citas_realizadas", "tratamientos_aceptados"):
            try: d[k] = float(str(r.get(k, "")).replace(",", "."))
            except ValueError: pass
        try: d["conversion"] = float(str(r.get("conversion_pct", "")).replace(",", ".")) / 100
        except ValueError: pass
        if "conversion" not in d and d.get("tratamientos_aceptados") is not None and d.get("consultas_recibidas"):
            d["conversion"] = d["tratamientos_aceptados"] / d["consultas_recibidas"]; d["_derivadas"] = ["conversion"]  # tratamientos aceptados ÷ consultas recibidas
        if "solicitudes_mes" not in d and d.get("consultas_recibidas") is not None: d["solicitudes_mes"] = d["consultas_recibidas"]; d.setdefault("_derivadas", []).append("solicitudes_mes")
        if d: out[n] = d
    return out

def evaluar(fs, sup, real=None, empresa="", fecha="", cov=None):
    """fs: hallazgos de informe.build. real: datos de la clínica o None. Devuelve lista de oportunidades."""
    real = real or {}; ops = []
    for x in fs:
        fid = x["id"]
        base = dict(categoria=categoria(fid), evidencias=[dict(texto=t, fuente=f, conf=c, tipo=EV.tipo_evidencia(f)) for t, f, c in x['ev']], identificador=f"{(empresa or 'x')[:24]}:{fid}", empresa=empresa, fecha_observacion=fecha, cobertura=(cov or {}).get('nivel'), id=fid, nombre=x["title"], area=x["area"], problema=x["why"], evidencia=[t for t, _, _ in x["ev"]],
                    fuentes=sorted({s for _, s, _ in x["ev"]}), confianza=x["conf"], solucion=x["fix"], kpi=x["kpi"])
        if fid in MAPA:
            modelo, grupo, clase = MAPA[fid]
            vs, faltan, hip = {}, [], []
            for v in VARS[modelo]:
                if v in EFECTO:  # lo que se espera conseguir: siempre escenarios, nunca un dato de la clínica
                    vs[v] = {e: sup[v][e] for e in econ.ESC}
                elif v in real: vs[v] = real[v]
                else:
                    vs[v] = sup[v]["probable"]; hip.append(v); faltan.append(PIDE[v])
            sol = sup["soluciones"][modelo]
            ci = real.get("coste_inicial", sol["coste_inicial"]); cm = real.get("coste_mensual", sol["coste_mensual"])
            calc = econ.calcular(modelo, vs, ci, cm)
            datos_reales = not hip
            ops.append(dict(base, clase=clase, estado="calculable" if datos_reales else "pendiente_datos", grupo=grupo, modelo=modelo,
                            calculo=calc, hipotesis={v: sup[v]["justificacion"] for v in hip}, efecto={v: sup[v]["justificacion"] for v in VARS[modelo] if v in EFECTO}, faltan=faltan,
                            solucion_nombre=sol["nombre"], costes_son_hipotesis=("coste_inicial" not in real or "coste_mensual" not in real)))
        elif fid in INDIRECTO:
            ops.append(dict(base, clase="C", estado="indirecto", grupo=None, modelo=None, calculo=None, hipotesis={}, faltan=[],
                            solucion_nombre="", costes_son_hipotesis=False))
        else:
            ops.append(dict(base, clase="C", estado="sin_cuantificar", grupo=None, modelo=None, calculo=None, hipotesis={}, faltan=[],
                            solucion_nombre="", costes_son_hipotesis=False))
    for o_, x in zip(ops, fs):
        o_.update(prioridad_eco(o_, x))
        o_["estado_validacion"] = ("validada con datos de la clínica" if o_["estado"] == "calculable" else "pendiente de datos de la clínica" if o_["estado"] == "pendiente_datos"
                                   else "observación sin impacto económico calculable"); o_["datos_necesarios"] = o_["faltan"]
        o_["dificultad"] = x["effort"]; o_["indicadores"] = [x["kpi"]]
    return ops

FACIL = {"Bajo": 1.0, "Medio": .6, "Alto": .35}
CONFF = {"alta": 1.0, "media": .6, "baja": .3}

def prioridad_eco(op, x):
    """Prioridad económica: impacto × confianza × facilidad × coste × dependencias × capacidad de medición. Explica el motivo."""
    imp = {"Alto": 3, "Medio": 2, "Bajo": 1}[x["impact"]]; conf = CONFF.get(op["confianza"], .3); fac = FACIL[x["effort"]]
    ci = None
    if op.get("calculo"): ci = op["calculo"]["entradas"]["coste_inicial"]
    cost = .75 if ci is None else 1.0 if ci <= 500 else .8 if ci <= 1000 else .6
    dep = .7 if op["estado"] == "pendiente_datos" else 1.0
    med = 1.0 if op["modelo"] or op["id"] in ("medicion", "resp", "ooh") else .6
    score = round(imp * conf * fac * cost * dep * med, 3)
    motivo = (f"impacto {x['impact'].lower()}, evidencia {op['confianza']}, esfuerzo {x['effort'].lower()}" + (", depende de datos de la clínica" if dep < 1 else "") + ("" if med == 1 else ", efecto difícil de medir"))
    return {"prioridad": score, "motivo_prioridad": motivo}

def total(ops, escenario="probable"):
    return econ.sumar_sin_solapes([o for o in ops if o["calculo"]], escenario) if any(o["calculo"] for o in ops) else 0.0
