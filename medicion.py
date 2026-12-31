"""Medición de resultados: situación inicial frente a resultado. Archivo: data/mediciones.json.
No atribuye automáticamente el cambio a la solución: calcula el margen «asociado a la mejora»
y rebaja la confianza si faltan datos o factores externos sin revisar."""
import json, os

PATH = "data/mediciones.json"
INDICADORES = ["consultas_recibidas", "consultas_atendidas", "consultas_sin_seguimiento", "citas_reservadas", "citas_realizadas",
               "tratamientos_aceptados", "margen_contribucion", "coste_adquisicion", "coste_solucion"]
MENOS_ES_MEJOR = {"consultas_sin_seguimiento", "coste_adquisicion", "coste_solucion"}

def cargar(path=PATH): return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []

def evolucion(inicial, actual, objetivo=None):
    """Valores por indicador (por mes). Devuelve cambios, diferencia con objetivo y mejora."""
    out = {}
    for k in INDICADORES:
        if k not in inicial or k not in actual: continue
        a, b = float(inicial[k]), float(actual[k]); d = dict(inicial=a, actual=b, cambio=round(b - a, 2), cambio_pct=(round((b - a) / a * 100, 1) if a else None))
        d["mejora"] = (b < a) if k in MENOS_ES_MEJOR else (b > a)
        if objetivo and k in objetivo: d["objetivo"] = float(objetivo[k]); d["falta_para_objetivo"] = round(float(objetivo[k]) - b, 2)
        out[k] = d
    return out

def confianza(meses_inicial, meses_actual, otros_factores, metodo_datos):
    """alta: ≥3 meses antes, ≥2 después, factores externos revisados y datos de agenda/CRM. Si no, media o baja."""
    pts = 0
    pts += 1 if meses_inicial >= 3 else 0
    pts += 1 if meses_actual >= 2 else 0
    pts += 1 if otros_factores is not None and len(otros_factores) >= 0 and otros_factores != "sin_revisar" else 0
    pts += 1 if metodo_datos in ("agenda", "crm", "registro") else 0
    return "alta" if pts == 4 else "media" if pts >= 2 else "baja"

def margen_asociado(inicial, actual, margen_trat, coste_mensual):
    """Margen incremental mensual asociado a la mejora = Δ tratamientos aceptados × margen por tratamiento − coste mensual. No es atribución causal."""
    if "tratamientos_aceptados" not in inicial or "tratamientos_aceptados" not in actual: return None
    bruto = (float(actual["tratamientos_aceptados"]) - float(inicial["tratamientos_aceptados"])) * float(margen_trat)
    return dict(bruto=round(bruto, 2), neto=round(bruto - float(coste_mensual), 2))

def medir(m):
    """m: dict con clinica, inicial, actual, objetivo, margen_trat, coste_mensual, meses_inicial, meses_actual, otros_factores, metodo_datos."""
    ev = evolucion(m["inicial"], m["actual"], m.get("objetivo"))
    conf = confianza(m.get("meses_inicial", 0), m.get("meses_actual", 0), m.get("otros_factores", "sin_revisar"), m.get("metodo_datos", ""))
    ma = margen_asociado(m["inicial"], m["actual"], m.get("margen_trat", 0), m.get("coste_mensual", 0))
    av = []
    if m.get("otros_factores", "sin_revisar") == "sin_revisar": av.append("Faltan por revisar otros factores (estacionalidad, campañas, cambios de equipo) antes de atribuir el cambio.")
    elif m.get("otros_factores"): av.append("Otros factores que pueden haber influido: " + "; ".join(m["otros_factores"]) + ".")
    av.append("El margen es asociado a la mejora; no se atribuye íntegramente a la solución.")
    return dict(clinica=m["clinica"], evolucion=ev, confianza=conf, margen_asociado_mes=ma, avisos=av)
