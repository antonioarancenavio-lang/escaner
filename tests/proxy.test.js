const assert = require('assert');
process.env.GITHUB_TOKEN = 'ghp_secreto'; process.env.PANEL_PASSWORD = 'clave-buena'; process.env.GITHUB_REPO = 'u/e';
const gh = require('../api/gh.js');
function res() { const r = { h: {}, code: 200, body: undefined, setHeader(k, v) { this.h[k] = v }, status(c) { this.code = c; return this }, json(o) { this.body = o; return this }, send(b) { this.body = b; return this }, end() { return this } }; return r; }
let llamadas = [];
global.fetch = async (u, o) => { llamadas.push([u, o]); return { status: 200, headers: { get: () => 'application/json' }, arrayBuffer: async () => Buffer.from('{"ok":1}') }; };
(async () => {
  let r = res(); await gh({ method: 'GET', headers: {} }, r); assert.strictEqual(r.body.configurado, true); assert(!JSON.stringify(r.body).includes('secreto'));
  r = res(); await gh({ method: 'POST', headers: { 'x-panel-password': 'mala' }, body: { method: 'GET', path: '/repos/u/e' } }, r); assert.strictEqual(r.code, 401); assert.strictEqual(llamadas.length, 0);
  const ok = (m, p, b) => gh({ method: 'POST', headers: { 'x-panel-password': 'clave-buena' }, body: { method: m, path: p, body: b } }, res());
  r = res(); await gh({ method: 'POST', headers: { 'x-panel-password': 'clave-buena' }, body: { method: 'GET', path: '/repos/u/e/contents/data/resumen.json?ref=main' } }, r); assert.strictEqual(r.code, 200); assert.strictEqual(llamadas.length, 1);
  assert.strictEqual(llamadas[0][1].headers.Authorization, 'Bearer ghp_secreto');
  const prohibidas = [['GET', '/repos/otro/repo'], ['DELETE', '/repos/u/e'], ['PATCH', '/repos/u/e', { private: false }], ['PATCH', '/repos/u/e', { private: true, name: 'x' }], ['PUT', '/repos/u/e/contents/.github/workflows/scan.yml'], ['PUT', '/repos/u/e/contents/scan.py'],
    ['GET', '/repos/u/e/contents/../../x'], ['POST', '/repos/u/e/actions/workflows/evil.yml/dispatches'], ['GET', '/user'], ['PUT', '/repos/u/e/actions/secrets/OTRA'], ['GET', '/repos/u/e/contents/a?x=$(id)']];
  for (const [m, p, b] of prohibidas) assert.strictEqual(gh.permitido(m, p, b), false, m + ' ' + p);
  const validas = [['GET', '/repos/u/e'], ['PATCH', '/repos/u/e', { private: true }], ['PUT', '/repos/u/e/contents/clinics.csv'], ['PUT', '/repos/u/e/contents/data/implantaciones.json'], ['POST', '/repos/u/e/actions/workflows/scan.yml/dispatches'], ['GET', '/repos/u/e/actions/workflows/buscar.yml/runs?per_page=1&branch=main'], ['PUT', '/repos/u/e/actions/secrets/PSI_API_KEY'], ['GET', '/repos/u/e/actions/secrets/public-key']];
  for (const [m, p, b] of validas) assert.strictEqual(gh.permitido(m, p, b), true, m + ' ' + p);
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
