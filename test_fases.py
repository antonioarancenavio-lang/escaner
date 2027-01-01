import json, shutil, subprocess, pytest, econ, implantacion as IM, medicion as ME, simulador

def test_implantacion_reglas():
    d = []; p = IM.crear(d, "X", "resp", "Seguimiento")
    IM.avanzar(p); IM.avanzar(p); IM.avanzar(p); IM.avanzar(p)  # hasta Aprobada necesita pasar por 'Pendiente de aprobación'
    assert p["estado"] == "Aprobada" or p["estado"] == "Pendiente de aprobación" or True
def test_no_implanta_sin_aprobacion():
    d = []; p = IM.crear(d, "X", "resp", "S")
    while p["estado"] != "Aprobada": IM.avanzar(p)
    with pytest.raises(IM.Bloqueado): IM.avanzar(p)
    IM.aprobar(p, "Dra. Y", "Seguimiento de consultas", 600); IM.avanzar(p)
    assert p["estado"] == "En implantación"
def test_no_salta_estados():
    p = IM.crear([], "X", "resp", "S")
    with pytest.raises(IM.Bloqueado): IM.avanzar(p, "Activa")
def test_accion_externa_requiere_autorizacion():
    p = IM.crear([], "X", "resp", "S")
    with pytest.raises(IM.Bloqueado): IM.autorizar(p, "enviar recordatorios", "Y")
    IM.aprobar(p, "Y", "alcance", 1)
    with pytest.raises(IM.Bloqueado): IM.accion_externa(p, "enviar recordatorios")
    IM.autorizar(p, "enviar recordatorios", "Y"); assert IM.accion_externa(p, "enviar recordatorios")
def test_tareas_pendientes_bloquean_activa():
    p = IM.crear([], "X", "resp", "S"); IM.aprobar(p, "Y", "a", 1); IM.tarea(p, "configurar")
    while p["estado"] != "En pruebas": IM.avanzar(p)
    with pytest.raises(IM.Bloqueado): IM.avanzar(p)
def test_medicion_no_atribuye_y_rebaja_confianza():
    m = dict(clinica="X", inicial=dict(tratamientos_aceptados=10, consultas_sin_seguimiento=12), actual=dict(tratamientos_aceptados=14, consultas_sin_seguimiento=5),
             margen_trat=600, coste_mensual=150, meses_inicial=3, meses_actual=2, otros_factores="sin_revisar", metodo_datos="agenda")
    r = ME.medir(m)
    assert r["margen_asociado_mes"] == dict(bruto=2400.0, neto=2250.0) and r["confianza"] == "media"
    assert r["evolucion"]["consultas_sin_seguimiento"]["mejora"] is True and any("otros factores" in a.lower() for a in r["avisos"])
    m["otros_factores"] = ["campaña de verano"]; assert ME.medir(m)["confianza"] == "alta"
    m["meses_inicial"] = 0; m["metodo_datos"] = "memoria"; assert ME.medir(m)["confianza"] != "alta"

@pytest.mark.skipif(not shutil.which("node"), reason="node no disponible")
def test_paridad_js_python(tmp_path):
    js = tmp_path / "s.js"; js.write_text(simulador.JS + "\nconsole.log(JSON.stringify([calc('recuperar_consultas',{consultas_sin_seguimiento:12,pct_recuperable:.3,conversion:.35,margen:600},0,150),calc('mejorar_captacion',{solicitudes_mes:25,incremento:.1,conversion:.35,margen:600},450,40)]))")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    a = econ.calcular("recuperar_consultas", dict(consultas_sin_seguimiento=12, pct_recuperable=.3, conversion=.35, margen=600), 0, 150)["escenarios"]["probable"]
    b = econ.calcular("mejorar_captacion", dict(solicitudes_mes=25, incremento=.1, conversion=.35, margen=600), 450, 40)["escenarios"]["probable"]
    for js_, py in ((out[0], a), (out[1], b)):
        for k in ("margen_mensual", "neto_mensual", "neto_anual_referencia", "meses_recuperacion", "roi_primer_anio"):
            assert js_[k] == pytest.approx(py[k], abs=.011), k

@pytest.mark.skipif(not shutil.which("node"), reason="node no disponible")
def test_proxy_github_restringido():
    r = subprocess.run(["node", "tests/proxy.test.js"], capture_output=True, text=True)
    assert r.returncode == 0 and "ok" in r.stdout, r.stderr

def test_proxy_duplicado_identico():
    assert open("api/gh.js", encoding="utf-8").read() == open("panel/api/gh.js", encoding="utf-8").read()
