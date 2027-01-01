// Proxy mínimo y restringido hacia la API de GitHub. El token vive solo en variables de entorno de Vercel.
// Variables: GITHUB_TOKEN, PANEL_PASSWORD, GITHUB_REPO (opcional, por defecto antonioarancenavio-lang/escaner)
const crypto = require('crypto');
const REPO = process.env.GITHUB_REPO || 'antonioarancenavio-lang/escaner';
const SECRETOS = '(PSI_API_KEY|GOOGLE_PLACES_KEY)';
// [método, ruta dentro del repositorio, validador opcional del cuerpo]
const PERMITIDO = [
  ['GET', /^$/],
  ['PATCH', /^$/, b => b && Object.keys(b).length === 1 && b.private === true],
  ['GET', /^\/contents\/[\w.\-\/]+$/],
  ['PUT', /^\/contents\/(clinics\.csv|respuestas\.csv|datos_clinica\.csv|data\/[\w.\-\/]+)$/],
  ['POST', /^\/actions\/workflows\/(scan|buscar)\.yml\/dispatches$/],
  ['GET', /^\/actions\/workflows\/(scan|buscar)\.yml\/runs$/],
  ['GET', /^\/actions\/secrets\/public-key$/],
  ['GET', new RegExp('^/actions/secrets/' + SECRETOS + '$')],
  ['PUT', new RegExp('^/actions/secrets/' + SECRETOS + '$')],
];
const h = s => crypto.createHash('sha256').update(String(s)).digest();
const pausa = ms => new Promise(r => setTimeout(r, ms));

function permitido(metodo, ruta, cuerpo) {
  const [path, query = ''] = String(ruta || '').split('?');
  if (!path.startsWith('/repos/' + REPO)) return false;
  if (path.includes('..') || path.includes('//') || /^\/repos\/[^/]+\/[^/]+\/contents\/\.github/i.test(path)) return false;
  if (!/^[\w=&.\-]*$/.test(query)) return false;
  const sub = path.slice(('/repos/' + REPO).length);
  return PERMITIDO.some(([m, re, val]) => m === metodo && re.test(sub) && (!val || val(cuerpo)));
}

module.exports = async (req, res) => {
  const token = process.env.GITHUB_TOKEN, pw = process.env.PANEL_PASSWORD;
  res.setHeader('Cache-Control', 'no-store');
  if (req.method === 'GET') return res.status(200).json({ proxy: true, configurado: !!(token && pw), repo: REPO });
  if (req.method !== 'POST') return res.status(405).json({ error: 'Método no permitido' });
  if (!token || !pw) return res.status(500).json({ error: 'Faltan GITHUB_TOKEN o PANEL_PASSWORD en Vercel.' });
  const dado = req.headers['x-panel-password'] || '';
  if (!crypto.timingSafeEqual(h(dado), h(pw))) { await pausa(800); return res.status(401).json({ error: 'Contraseña incorrecta' }); }
  let b = req.body; if (typeof b === 'string') { try { b = JSON.parse(b); } catch (e) { b = null; } }
  if (!b || !permitido(String(b.method || 'GET').toUpperCase(), b.path, b.body)) return res.status(403).json({ error: 'Operación no permitida' });
  const r = await fetch('https://api.github.com' + b.path, {
    method: String(b.method || 'GET').toUpperCase(),
    headers: { Authorization: 'Bearer ' + token, Accept: b.accept || 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'escaner-panel', 'Content-Type': 'application/json' },
    body: b.body === undefined ? undefined : JSON.stringify(b.body),
  });
  const buf = Buffer.from(await r.arrayBuffer());
  res.status(r.status); res.setHeader('Content-Type', r.headers.get('content-type') || 'application/octet-stream');
  return res.send(buf.length ? buf : undefined) || res.end();
};
module.exports.permitido = permitido;
