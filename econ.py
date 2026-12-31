"""Motor económico determinista. Sin IA ni red. Todas las cifras salen de aquí.

Reglas: margen de contribución (no facturación); escenarios conservador/probable/optimista;
resultado antes y después de costes; anual = mensual × 12 solo como referencia constante;
las oportunidades que comparten `grupo` no se suman (se toma la mayor).
"""
VERSION = "1.0"
ESC = ("conservador", "probable", "optimista")

def _f(x): return float(x)

def recuperar_consultas(v):
    """Consultas sin seguimiento × % recuperable × conversión × margen por tratamiento."""
    return _f(v["consultas_sin_seguimiento"]) * _f(v["pct_recuperable"]) * _f(v["conversion"]) * _f(v["margen"])

def mejorar_captacion(v):
    """Solicitudes web/mes × incremento esperado × conversión × margen por tratamiento."""
    return _f(v["solicitudes_mes"]) * _f(v["incremento"]) * _f(v["conversion"]) * _f(v["margen"])

FORMULAS = {
    "recuperar_consultas": (recuperar_consultas, "consultas sin seguimiento × % recuperable × conversión × margen por tratamiento"),
    "mejorar_captacion": (mejorar_captacion, "solicitudes web al mes × incremento esperado × conversión × margen por tratamiento"),
}

def calcular(modelo, variables, coste_inicial=0.0, coste_mensual=0.0):
    """variables: {nombre: {"conservador": x, "probable": y, "optimista": z}} o valor fijo.
    Devuelve dict por escenario con margen bruto, neto de coste recurrente, anual y recuperación."""
    fn, texto = FORMULAS[modelo]
    out = {"modelo": modelo, "formula": texto, "version_formulas": VERSION, "entradas": {"variables": variables, "coste_inicial": coste_inicial, "coste_mensual": coste_mensual}, "escenarios": {}}
    for e in ESC:
        v = {k: (x[e] if isinstance(x, dict) else x) for k, x in variables.items()}
        bruto = fn(v); neto = bruto - coste_mensual
        out["escenarios"][e] = dict(
            variables=v, margen_mensual=round(bruto, 2), coste_mensual=round(coste_mensual, 2),
            neto_mensual=round(neto, 2), neto_anual_referencia=round(neto * 12, 2),
            coste_inicial=round(coste_inicial, 2),
            meses_recuperacion=(round(coste_inicial / neto, 1) if neto > 0 and coste_inicial > 0 else (0.0 if neto > 0 else None)),
            roi_primer_anio=(round((neto * 12 - coste_inicial) / coste_inicial, 2) if coste_inicial > 0 else None))
    return out

def sumar_sin_solapes(ops, escenario="probable"):
    """ops: [{"grupo":..., "calculo": calcular(...)}]. Dentro de un grupo solo cuenta la mayor."""
    mejor = {}
    for o in ops:
        n = o["calculo"]["escenarios"][escenario]["neto_mensual"]
        g = o.get("grupo") or id(o)
        if g not in mejor or n > mejor[g]: mejor[g] = n
    return round(sum(max(0, x) for x in mejor.values()), 2)

def reproducir(registro):
    """Recalcula un cálculo guardado con sus mismas entradas y devuelve True si el resultado coincide."""
    if registro["version_formulas"] != VERSION: raise ValueError("Versión de fórmulas distinta: " + registro["version_formulas"])
    e = registro["entradas"]
    return calcular(registro["modelo"], e["variables"], e["coste_inicial"], e["coste_mensual"])["escenarios"] == registro["escenarios"]
