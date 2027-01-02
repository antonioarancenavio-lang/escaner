"""Pruebas de aceptación con los cinco informes reales (datos del análisis de diciembre de 2026)."""
import json, os, re, glob, pytest
import econ, evidencia as EV, oportunidades as OP, comercial, dashboard, implantacion as IM
AQUI = os.path.join(os.path.dirname(__file__), "fixtures")
if not os.path.exists(f"{AQUI}/resumen.json"):
    pytest.skip("Informes reales no incluidos en el repositorio (tests/fixtures/ es local); se omiten estas pruebas.", allow_module_level=True)
RES = json.load(open(f"{AQUI}/resumen.json", encoding="utf-8"))
CALC = json.load(open(f"{AQUI}/calculos.json", encoding="utf-8"))
def textos(sub): 
    for f in sorted(glob.glob(f"{AQUI}/{sub}/*.html")): yield os.path.basename(f), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8").read()))
PROHIBIDAS = re.compile(r"dinero que (estás|estáis|estan) perdiendo|estás perdiendo|estáis perdiendo|pierdes|pérdida demostrada de \d", re.I)

def test_cinco_clinicas(): assert len(RES) == 5

def test_1_sin_perdidas_ficticias():
    for n, t in list(textos("cliente")) + list(textos("comercial")):
        assert not PROHIBIDAS.search(t), n

def test_3_6_identifica_datos_faltantes_y_cobertura():
    for n, t in textos("comercial"): assert "Cobertura del análisis" in t, n
    for n, t in textos("cliente"): assert "Cobertura de la auditoría" in t, n
    assert RES["Clínica Santos Dental"]["cobertura"]["nivel"] == "preliminar"
    t = dict(textos("comercial"))["clinica-santos-dental.html"]; assert "preliminar" in t and "no es concluyente" in t

def test_6_cobertura_distinta_no_mismo_nivel():
    niveles = {k: v["cobertura"]["nivel"] for k, v in RES.items()}
    assert niveles["Clínica Santos Dental"] != niveles["Clínica Vélez"]

def test_12_sin_importes_estimados_cuando_no_hay_datos_reales():
    for k, v in RES.items():
        assert not v["potencial_mes"]["con_datos_reales"] and v["potencial_mes"]["probable_tras_costes"] == 0
    for n, t in textos("comercial"):
        assert "tras costes" not in t and "Cuantificado con datos de la clínica" not in t, n
        assert "hipótesis" not in t.lower(), n

def test_2_facturacion_no_es_margen():
    for n, t in textos("comercial"): assert "facturación" not in t.lower() or "margen" in t.lower(), n

def test_7_ingles_solo_con_evidencia_y_nunca_si_ya_existe():
    t = dict(textos("cliente"))["clinica-velez.html"]
    assert "Ofrecer las páginas clave en inglés" not in t  # ya tiene versión en inglés detectada

def test_4_5_hallazgos_con_fuente_y_ausencias_no_son_alta_con_lectura_parcial():
    t = dict(textos("cliente"))["clinica-santos-dental.html"]
    assert "Fuente" in t or "fuente" in t
    assert RES["Clínica Santos Dental"]["cobertura"]["limita_ausencias"] is True
    assert "Mostrar cómo contactar sin hacer scroll en el móvil" in RES["Clínica Santos Dental"]["por_confirmar"]

def test_no_recomendaciones_genericas_identicas():
    sets = [tuple(o["titulo"] for o in v["oportunidades"]) for v in RES.values()]
    assert len(set(sets)) >= 4

def test_9_calculos_reproducibles():
    for n, c in CALC.items():
        for x in c["calculos"]: assert econ.reproducir(x["registro"]), n
    op = OP.evaluar([dict(id="cita", title="t", area="a", why="w", ev=[("e", "http://x", "alta")], fix="f", kpi="k", conf="alta", impact="Alto", effort="Bajo", prio=1)], OP.cargar_supuestos(), dict(solicitudes_mes=30, conversion=.4, margen=500, coste_inicial=500, coste_mensual=50))[0]
    reg = json.loads(json.dumps(op["calculo"])); assert econ.reproducir(reg)
    reg["entradas"]["variables"]["margen"] = 1; assert not econ.reproducir(reg)

def test_8_no_cuenta_dos_veces():
    fs = [dict(id=i, title=i, area="a", why="w", ev=[("e", "http://x", "alta")], fix="f", kpi="k", conf="alta", impact="Alto", effort="Bajo", prio=1) for i in ("cita", "agenda", "clic")]
    ops = OP.evaluar(fs, OP.cargar_supuestos(), None)
    assert OP.total(ops) == max(o["calculo"]["escenarios"]["probable"]["neto_mensual"] for o in ops)

def test_roi_no_se_calcula_sin_datos():
    from informe import econ_html
    fs = [dict(id="resp", title="Responder", area="a", why="w", ev=[("e", "http://x", "alta")], fix="f", kpi="k", conf="alta", impact="Alto", effort="Bajo", prio=1)]
    h = econ_html(OP.evaluar(fs, OP.cargar_supuestos(), None), True)
    assert "Datos insuficientes para calcular el ROI" in h and "Recuperación" not in h

def test_prioridad_evidencia_solida_supera_impacto_hipotetico_con_evidencia_baja():
    alto_baja = dict(id="resp", title="a", area="a", why="w", ev=[("e", "u", "baja")], fix="f", kpi="k", conf="baja", impact="Alto", effort="Alto", prio=1)
    modesto_alta = dict(id="meta", title="b", area="a", why="w", ev=[("e", "u", "alta")], fix="f", kpi="k", conf="alta", impact="Medio", effort="Bajo", prio=1)
    a, b = OP.evaluar([alto_baja, modesto_alta], OP.cargar_supuestos(), None)
    assert b["prioridad"] > a["prioridad"]

def test_validado_separado_de_potencial():
    d = dashboard.datos("tests/fixtures/resumen.json" if os.path.exists("tests/fixtures/resumen.json") else f"{AQUI}/resumen.json")
    assert d["pot_real"] == 0 and d["validado"] == 0
    h = dashboard.pagina(d); assert "Potencial estimado" in h and "resultado validado" in h and "Resultado medido" in h

def test_10_scanner_operativo_compila():
    import py_compile
    for m in ("scan", "deep", "render", "psi", "places", "informe", "outreach", "discover", "topdf"):
        py_compile.compile(os.path.join(os.path.dirname(__file__), "..", m + ".py"), doraise=True)

def test_informe_comercial_sigue_los_siete_apartados():
    for n, t in textos("comercial"):
        for ap in ("1. Resumen ejecutivo", "2. Oportunidades detectadas", "3. Evidencias", "4. Impacto potencial", "5. Datos que faltan", "6. Soluciones recomendadas", "7. Próximo paso"):
            assert ap in t, (n, ap)
        assert "Diagnóstico económico" in t or "diagnóstico económico" in t, n

def test_informe_interno_incluye_anexo_de_negocio():
    for n, t in textos("interno"):
        for ap in ("Anexo interno de negocio", "Oportunidades (registro)", "Soluciones posibles, costes y riesgos", "Plan de implantación", "Métricas y línea base", "Riesgos del proyecto", "Cobertura de la auditoría"):
            assert ap in t, (n, ap)
