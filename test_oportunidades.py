import oportunidades as OP, econ

def fh(i, conf="alta"):
    return dict(id=i, title="T " + i, area="A", why="porque", ev=[("evidencia " + i, "http://x", "alta")], fix="arreglo", kpi="kpi", conf=conf, impact="Medio", effort="Bajo", prio=1)

SUP = OP.cargar_supuestos()

def test_estados_sin_forzar_cifra():
    ops = {o["id"]: o for o in OP.evaluar([fh("resp"), fh("perf"), fh("ssl")], SUP)}
    assert ops["resp"]["estado"] == "pendiente_datos" and ops["resp"]["hipotesis"]
    assert ops["perf"]["estado"] == "indirecto" and ops["perf"]["calculo"] is None
    assert ops["ssl"]["estado"] == "sin_cuantificar"

def test_con_datos_reales_es_calculable():
    real = dict(consultas_sin_seguimiento=12, conversion=.35, margen=600, coste_inicial=0, coste_mensual=150)
    o = OP.evaluar([fh("resp")], SUP, real)[0]
    assert o["estado"] == "calculable" and not o["hipotesis"]
    e = o["calculo"]["escenarios"]
    assert e["probable"]["neto_mensual"] == 606.0  # 12 × 30 % × 35 % × 600 − 150
    assert e["conservador"]["margen_mensual"] < e["probable"]["margen_mensual"] < e["optimista"]["margen_mensual"]

def test_solapes_no_suman():
    ops = OP.evaluar([fh("cita"), fh("agenda"), fh("clic")], SUP)
    uno = max(o["calculo"]["escenarios"]["probable"]["neto_mensual"] for o in ops)
    assert OP.total(ops) == round(max(0, uno), 2)

def test_html_cliente_sin_cifras_de_hipotesis():
    import informe
    ops = OP.evaluar([fh("resp")], SUP)
    assert "€" not in informe.econ_html(ops, False).split("Para cuantificarlo")[0].replace("Clase", "")
    assert "Hipótesis" in informe.econ_html(ops, True)

def test_datos_ampliados_derivan_conversion(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("clinica,consultas_recibidas,tratamientos_aceptados,margen,consultas_sin_seguimiento\nX,100,25,600,12\n", encoding="utf-8")
    d = OP.cargar_datos(str(p))["X"]
    assert d["conversion"] == .25 and "conversion" in d["_derivadas"]
    o = OP.evaluar([fh("resp")], SUP, d)[0]
    assert o["estado"] == "calculable"

def test_solicitud_sin_datos_de_pacientes():
    import solicitud
    h = solicitud.pagina("Clínica X", "Yo", ["consultas al mes"])
    assert "no necesitamos nombres" in h.lower() and "agregados" in h and "consultas al mes" in h

def test_anexo_interno_completo():
    import interno
    fs = [fh("resp"), fh("cita"), fh("perf")]
    h = interno.seccion(OP.evaluar(fs, SUP, dict(consultas_sin_seguimiento=12, conversion=.35, margen=600)), dict(nivel="amplia"), "X")
    for t in ("Fórmulas, variables e hipótesis", "Datos pendientes", "Soluciones posibles, costes y riesgos", "Plan de implantación", "Métricas y línea base", "Riesgos del proyecto", "hipótesis:", "dato de la clínica"):
        assert t in h, t
    assert "Sin oportunidades con evidencia alta" in interno.seccion([], None, "X")
