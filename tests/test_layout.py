import pytest, tempfile, os
pw = pytest.importorskip("playwright.sync_api")
import oportunidades as OP, comercial

def fh(i, t, imp="Alto", ev=2):
    return dict(id=i, title=t, area="A", why="Un paciente que no encuentra cómo pedir cita desde el móvil suele probar con otra clínica y no vuelve, de modo que se pierde una oportunidad de atenderle bien.",
                ev=[(f"{t}: observación larga con detalle suficiente para ocupar dos líneas en la tabla de evidencias del informe {k}", "https://www.clinica-ejemplo-dental.es/servicios/", "alta") for k in range(ev)],
                fix="f", kpi="k", conf="alta", impact=imp, effort="Medio", prio=9)

@pytest.mark.parametrize("real", [None, dict(solicitudes_mes=30, conversion=.4, margen=500, consultas_sin_seguimiento=10, coste_inicial=500, coste_mensual=50)])
def test_tres_paginas_sin_desbordar(real):
    fs = [fh("cita", "Hacer visible cómo pedir cita"), fh("resp", "Responder en menos de un día"), fh("perf", "Acelerar la web en móvil", "Medio"), fh("meta", "Completar etiquetas", "Bajo"), fh("medicion", "Medir el origen de las citas", "Medio")]
    ops = OP.evaluar(fs, OP.cargar_supuestos(), real, "Clínica Ejemplo con un nombre bastante largo S.L.", "2027-01-02", dict(nivel="parcial", aviso="Cobertura parcial: algunas secciones de la web no se han leído.", leidas=4, detectadas=30))
    h = comercial.pagina("Clínica Ejemplo con un nombre bastante largo S.L.", {}, 71, fs, ops, "Antonio Pradas", "La mayor oportunidad: hacer visible cómo pedir cita.", dict(nivel="parcial", aviso="Cobertura parcial: algunas secciones de la web no se han leído.", leidas=4, detectadas=30))
    f = os.path.join(tempfile.mkdtemp(), "c.html"); open(f, "w", encoding="utf-8").write(h)
    with pw.sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 718, "height": 1000}); pg.goto("file://" + f); pg.emulate_media(media="print")
        m = pg.evaluate("[...document.querySelectorAll('.page')].map(e=>{const f=e.querySelector('footer').getBoundingClientRect().top;const last=[...e.children].filter(x=>x.tagName!='FOOTER').pop().getBoundingClientRect().bottom;return Math.round(f-last)})")
        b.close()
    assert len(m) == 3 and min(m) > 5, m
