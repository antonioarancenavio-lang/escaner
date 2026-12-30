import econ
def test_ejemplo_spec():
    c = econ.calcular("recuperar_consultas", dict(consultas_sin_seguimiento=12, pct_recuperable=.30, conversion=.35, margen=600), 0, 150)
    e = c["escenarios"]["probable"]
    assert e["margen_mensual"] == 756.0 and e["neto_mensual"] == 606.0 and e["neto_anual_referencia"] == 7272.0
def test_recuperacion_y_negativo():
    c = econ.calcular("mejorar_captacion", dict(solicitudes_mes=10, incremento=.1, conversion=.5, margen=100), 300, 100)
    assert c["escenarios"]["probable"]["neto_mensual"] == -50 and c["escenarios"]["probable"]["meses_recuperacion"] is None
    c = econ.calcular("mejorar_captacion", dict(solicitudes_mes=100, incremento=.1, conversion=.5, margen=100), 300, 100)
    assert c["escenarios"]["probable"]["neto_mensual"] == 400 and c["escenarios"]["probable"]["meses_recuperacion"] == .8
def test_escenarios_ordenados():
    v = {k: {"conservador": a, "probable": b, "optimista": c} for k, (a, b, c) in dict(consultas_sin_seguimiento=(6,12,18), pct_recuperable=(.15,.3,.45), conversion=(.25,.35,.45), margen=(400,600,800)).items()}
    e = econ.calcular("recuperar_consultas", v)["escenarios"]
    assert e["conservador"]["margen_mensual"] < e["probable"]["margen_mensual"] < e["optimista"]["margen_mensual"]
def test_sin_solapes():
    a = econ.calcular("mejorar_captacion", dict(solicitudes_mes=100, incremento=.1, conversion=.5, margen=100))
    b = econ.calcular("mejorar_captacion", dict(solicitudes_mes=100, incremento=.2, conversion=.5, margen=100))
    c = econ.calcular("recuperar_consultas", dict(consultas_sin_seguimiento=10, pct_recuperable=.5, conversion=.5, margen=100))
    assert econ.sumar_sin_solapes([{"grupo": "web", "calculo": a}, {"grupo": "web", "calculo": b}, {"grupo": "seg", "calculo": c}]) == 1000 + 250
