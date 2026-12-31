"""reports/dashboard.html: vista general. Separa SIEMPRE el potencial estimado del resultado medido."""
import json, os, html, implantacion as IM, medicion as ME
E = html.escape
eur = lambda x: f"{x:,.0f}".replace(",", ".") + " €"

def datos(resumen_path="reports/resumen.json"):
    R = json.load(open(resumen_path, encoding="utf-8")) if os.path.exists(resumen_path) else {}
    imps, meds = IM.cargar(), ME.cargar()
    ops = [o for v in R.values() for o in v.get("economia", [])]
    pot_real = sum(v["potencial_mes"]["probable_tras_costes"] for v in R.values() if v.get("potencial_mes", {}).get("con_datos_reales"))
    pot_hip = sum(v["potencial_mes"]["probable_tras_costes"] for v in R.values() if v.get("potencial_mes", {}).get("solo_hipotesis") and not v["potencial_mes"]["con_datos_reales"])
    cnt = lambda est: sum(1 for p in imps if p["estado"] in est)
    resultados = [ME.medir(m) for m in meds]
    medido = sum(r["margen_asociado_mes"]["neto"] for r in resultados if r["margen_asociado_mes"])
    validado = sum(r["margen_asociado_mes"]["neto"] for r in resultados if r["margen_asociado_mes"] and r["confianza"] == "alta")
    coste = sum(IM.coste_total(p) for p in imps)
    return dict(analizadas=len(R), oportunidades=len(ops), pendientes=sum(1 for o in ops if o["estado"] == "pendiente_datos"),
                pot_real=pot_real, pot_hip=pot_hip, propuestas=cnt(IM.ESTADOS[2:4]) + cnt(IM.ESTADOS[4:]), aprobadas=sum(1 for p in imps if p["aprobacion"]),
                activas=cnt(["En implantación", "En pruebas", "Activa", "En seguimiento"]), resultados=resultados, medido=medido, validado=validado, coste=coste,
                retorno=(round(medido * 12 / coste, 2) if coste else None), n_med=len(meds))

def pagina(d):
    k = lambda v, t, s="": f"<div class='k'><b>{v}</b><span>{t}</span><em>{s}</em></div>"
    ret = "—" if d["retorno"] is None else f"{d['retorno']:g}×".replace(".", ",")
    rows = "".join(f"<tr><td>{E(r['clinica'])}</td><td>{E(r['confianza'])}</td><td>{eur(r['margen_asociado_mes']['neto']) if r['margen_asociado_mes'] else '—'}</td><td class='s'>{E(' '.join(r['avisos'][:1]))}</td></tr>" for r in d["resultados"])
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dashboard</title>
<style>:root{{--ink:#14213d;--mut:#5b6678;--line:#dde3ec;--soft:#f3f6fb;--acc:#1f4fd8;--warn:#9a6700}}body{{font:15px/1.5 system-ui,sans-serif;color:var(--ink);max-width:980px;margin:0 auto;padding:20px 16px}}
.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}}.k{{border:1px solid var(--line);border-radius:10px;padding:12px;background:var(--soft)}}.k b{{font-size:24px;display:block}}.k span{{color:var(--mut);font-size:13px}}.k em{{display:block;font-size:11.5px;color:var(--warn);font-style:normal}}
h2{{border-bottom:2px solid var(--acc);padding-bottom:4px;margin-top:26px}}.mut{{color:var(--mut)}}.est{{border-left:5px solid var(--warn);padding-left:10px}}.med{{border-left:5px solid #0f8a5f;padding-left:10px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}}.s{{font-size:12.5px;color:var(--mut)}}</style>
<h1>Dashboard</h1><p class="mut">Potencial estimado y resultado medido van siempre por separado: el primero son hipótesis; el segundo, datos de clínicas.</p>
<h2>Actividad</h2><div class="g">{k(d['analizadas'],'empresas analizadas')}{k(d['oportunidades'],'oportunidades detectadas')}{k(d['pendientes'],'pendientes de validar','necesitan datos de la clínica')}{k(d['propuestas'],'soluciones propuestas')}{k(d['aprobadas'],'soluciones aprobadas')}{k(d['activas'],'implantaciones activas')}</div>
<h2 class="est">Potencial estimado (no es dinero conseguido)</h2><div class="g">{k(eur(d['pot_real'])+'/mes','con datos de la clínica','escenario probable, tras costes, sin solapes')}{k(eur(d['pot_hip'])+'/mes','solo con hipótesis','orientativo; confirmar con datos reales')}</div>
<h2 class="med">Resultado medido</h2><div class="g">{k(eur(d['medido'])+'/mes','margen incremental medido (asociado a la mejora)','no se atribuye íntegramente a la solución')}{k(eur(d['validado'])+'/mes','resultado validado','solo mediciones de confianza alta')}{k(eur(d['coste']),'costes de implantación')}{k(ret,'retorno observado','margen anual asociado ÷ costes')}{k(d['n_med'],'mediciones registradas')}</div>
{('<table><tr><th>Clínica</th><th>Confianza</th><th>Margen/mes asociado</th><th>Nota</th></tr>'+rows+'</table>') if rows else '<p class="mut">Aún no hay mediciones. Se registran en data/mediciones.json cuando una implantación lleva meses activa.</p>'}
</html>"""

if __name__ == "__main__":
    os.makedirs("reports", exist_ok=True); open("reports/dashboard.html", "w", encoding="utf-8").write(pagina(datos())); print("reports/dashboard.html")
