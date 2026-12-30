import oportunidades as OP, econ

def fh(i, conf="alta"):
    return dict(id=i, title="T " + i, area="A", why="porque", ev=[("evidencia " + i, "http://x", "alta")], fix="arreglo", kpi="kpi", conf=conf)

SUP = OP.cargar_supuestos()

def test_estados_sin_forzar_cifra():
    ops = {o["id"]: o for o in OP.evaluar([fh("resp"), fh("perf"), fh("ssl")], SUP)}
    assert ops["resp"]["estado"] == "pendiente_datos" and ops["resp"]["hipotesis"]
    assert ops["perf"]["estado"] == "indirecto" and ops["perf"]["calculo"] is None
    assert ops["ssl"]["estado"] == "sin_cuantificar"

def test_con_datos_reales_es_calculable():
    real = dict(consultas_sin_seguimiento=12, conversion=.35, margen=600, coste_inicial=0, coste_mensual=150)
    o = OP.evaluar([fh("resp")], {**SUP, "pct_recuperable": {**SUP["pct_recuperable"], "probable": .30}}, real)[0]
    assert o["estado"] == "pendiente_datos"  # el % recuperable sigue siendo hipótesis
    real["pct_recuperable"] = .30
    o = OP.evaluar([fh("resp")], SUP, real)[0]
    assert o["estado"] == "calculable" and o["calculo"]["escenarios"]["probable"]["neto_mensual"] == 606.0

def test_solapes_no_suman():
    ops = OP.evaluar([fh("cita"), fh("agenda"), fh("clic")], SUP)
    uno = max(o["calculo"]["escenarios"]["probable"]["neto_mensual"] for o in ops)
    assert OP.total(ops) == round(max(0, uno), 2)

def test_html_cliente_sin_cifras_de_hipotesis():
    import informe
    ops = OP.evaluar([fh("resp")], SUP)
    assert "€" not in informe.econ_html(ops, False).split("Para cuantificarlo")[0].replace("Clase", "")
    assert "Hipótesis" in informe.econ_html(ops, True)
