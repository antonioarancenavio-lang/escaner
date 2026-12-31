"""Genera reports/simulador.html: simulador interactivo con la MISMA fórmula que econ.py (hay test de paridad)."""
import json, oportunidades as OP

JS = r"""
const F={recuperar_consultas:v=>v.consultas_sin_seguimiento*v.pct_recuperable*v.conversion*v.margen,
         mejorar_captacion:v=>v.solicitudes_mes*v.incremento*v.conversion*v.margen};
function calc(modelo,v,ci,cm){const b=F[modelo](v),n=b-cm;return {margen_mensual:Math.round(b*100)/100,neto_mensual:Math.round(n*100)/100,
 neto_anual_referencia:Math.round(n*1200)/100,meses_recuperacion:n>0?(ci>0?Math.round(ci/n*10)/10:0):null,
 roi_primer_anio:ci>0?Math.round((n*12-ci)/ci*100)/100:null}}
if(typeof module!=='undefined')module.exports={calc};
"""

def pagina(sup):
    cfg = {"supuestos": {k: sup[k] for k in ("pct_recuperable", "conversion", "incremento", "margen", "solicitudes_mes", "consultas_sin_seguimiento")},
           "soluciones": sup["soluciones"], "vars": OP.VARS, "pide": OP.PIDE, "efecto": list(OP.EFECTO)}
    return """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Simulador de impacto</title>
<style>:root{--ink:#14213d;--mut:#5b6678;--line:#dde3ec;--soft:#f3f6fb;--acc:#1f4fd8}body{font:15px/1.5 system-ui,sans-serif;color:var(--ink);max-width:980px;margin:0 auto;padding:20px 16px;background:#fff}
h1{margin:0 0 4px}.mut{color:var(--mut)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin:14px 0}label{display:block;font-weight:600;font-size:13px;margin-bottom:3px}
input,select{width:100%;padding:8px;border:1px solid var(--line);border-radius:8px;font:inherit}.box{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;background:var(--soft)}
table{width:100%;border-collapse:collapse}td,th{padding:7px 8px;border-bottom:1px solid var(--line);text-align:right}td:first-child,th:first-child{text-align:left}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 14px;font:600 14px system-ui;cursor:pointer}button.g{background:transparent;color:var(--acc);border:1px solid var(--acc)}
.neg{color:#b42318}.note{font-size:13px;color:var(--mut)}</style>
<h1>Simulador de impacto</h1><p class="mut">Cambia las variables y mira el resultado. Margen de contribución, no facturación. Los valores por defecto son <b>hipótesis</b>, no datos de ninguna clínica.</p>
<div class="grid"><div><label for="m">Oportunidad</label><select id="m"><option value="recuperar_consultas">Recuperar consultas sin seguimiento</option><option value="mejorar_captacion">Mejorar la captación (solicitud de cita)</option></select></div>
<div><label for="nom">Nombre del escenario</label><input id="nom" placeholder="p. ej. Clínica X, prudente"></div></div>
<div class="grid" id="vars"></div>
<div class="grid"><div><label for="ci">Coste inicial de implantación (€)</label><input id="ci" type="number" min="0"></div><div><label for="cm">Coste mensual de mantenimiento (€)</label><input id="cm" type="number" min="0"></div></div>
<div class="box"><table id="res"><thead><tr><th>Escenario</th><th>Margen/mes</th><th>Tras coste/mes</th><th>Referencia anual*</th><th>Recuperación</th><th>ROI 1.er año</th></tr></thead><tbody></tbody></table>
<p class="note">*Anual = mensual × 12 suponiendo resultado constante, algo no garantizado. «Conservador/Probable/Optimista» varían solo el efecto esperado (% recuperable o incremento).</p></div>
<div><button id="save">Guardar escenario</button> <button class="g" id="clr">Borrar guardados</button></div>
<h2>Escenarios guardados</h2><div class="box"><table id="sv"><thead><tr><th>Nombre</th><th>Oportunidad</th><th>Probable/mes tras coste</th><th>Conservador</th><th>Optimista</th><th>Recuperación (probable)</th></tr></thead><tbody></tbody></table><p class="note" id="svn">Aún no hay escenarios guardados.</p></div>
<script>const CFG=""" + json.dumps(cfg, ensure_ascii=False) + ";" + JS + r"""
const $=i=>document.getElementById(i),ESC=['conservador','probable','optimista'];
const eur=x=>x==null?'—':x.toLocaleString('es-ES',{maximumFractionDigits:0})+' €';
let KEY='simulador_escenarios';function load(){try{return JSON.parse(localStorage.getItem(KEY)||'[]')}catch(e){return[]}}function store(a){try{localStorage.setItem(KEY,JSON.stringify(a))}catch(e){}}
function draw(){const m=$('m').value;$('vars').innerHTML='';CFG.vars[m].forEach(k=>{const ef=CFG.efecto.includes(k),pct=['conversion','pct_recuperable','incremento'].includes(k),s=CFG.supuestos[k];
 const d=document.createElement('div');if(ef){d.innerHTML=`<label>${CFG.pide[k]} (conservador / probable / optimista, ${pct?'%':''})</label><div style="display:flex;gap:6px">${ESC.map(e=>`<input data-k="${k}" data-e="${e}" type="number" step="any" value="${pct?s[e]*100:s[e]}">`).join('')}</div>`}
 else d.innerHTML=`<label>${CFG.pide[k]}${pct?' (%)':''}</label><input data-k="${k}" type="number" step="any" value="${pct?s.probable*100:s.probable}">`;$('vars').appendChild(d)});
 const sol=CFG.soluciones[m];if(!$('ci').dataset.u||$('ci').dataset.m!==m){$('ci').value=sol.coste_inicial;$('cm').value=sol.coste_mensual;$('ci').dataset.m=m;$('ci').dataset.u='1'}run()}
function vals(){const m=$('m').value,o={};document.querySelectorAll('#vars input').forEach(i=>{const k=i.dataset.k,pct=['conversion','pct_recuperable','incremento'].includes(k),v=parseFloat(i.value)||0,x=pct?v/100:v;if(i.dataset.e){(o[k]=o[k]||{})[i.dataset.e]=x}else o[k]=x});return o}
function run(){const m=$('m').value,v=vals(),ci=parseFloat($('ci').value)||0,cm=parseFloat($('cm').value)||0,r={};
 ESC.forEach(e=>{const x={};Object.keys(v).forEach(k=>x[k]=typeof v[k]==='object'?v[k][e]:v[k]);r[e]=calc(m,x,ci,cm)});
 $('res').tBodies[0].innerHTML=ESC.map(e=>{const q=r[e];return `<tr><td>${e[0].toUpperCase()+e.slice(1)}</td><td>${eur(q.margen_mensual)}</td><td class="${q.neto_mensual<0?'neg':''}">${eur(q.neto_mensual)}</td><td>${eur(q.neto_anual_referencia)}</td><td>${q.meses_recuperacion==null?'No recupera':String(q.meses_recuperacion).replace('.',',')+' meses'}</td><td>${q.roi_primer_anio==null?'—':Math.round(q.roi_primer_anio*100)+' %'}</td></tr>`}).join('');return r}
function list(){const a=load();$('svn').hidden=a.length>0;$('sv').tBodies[0].innerHTML=a.map(s=>`<tr><td>${s.nombre}</td><td>${s.modelo==='recuperar_consultas'?'Consultas':'Captación'}</td><td>${eur(s.r.probable.neto_mensual)}</td><td>${eur(s.r.conservador.neto_mensual)}</td><td>${eur(s.r.optimista.neto_mensual)}</td><td>${s.r.probable.meses_recuperacion==null?'No recupera':String(s.r.probable.meses_recuperacion).replace('.',',')+' meses'}</td></tr>`).join('')}
document.addEventListener('input',run);$('m').addEventListener('change',()=>{$('ci').dataset.u='';draw()});
$('save').addEventListener('click',()=>{const a=load();a.push({nombre:$('nom').value||('Escenario '+(a.length+1)),modelo:$('m').value,r:run()});store(a);list()});
$('clr').addEventListener('click',()=>{store([]);list()});draw();list();</script></html>"""

if __name__ == "__main__":
    import os
    os.makedirs("reports", exist_ok=True)
    open("reports/simulador.html", "w", encoding="utf-8").write(pagina(OP.cargar_supuestos())); print("reports/simulador.html")
