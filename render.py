#!/usr/bin/env python3
"""Abre la portada y las páginas de contacto de cada clínica con un navegador real (Chromium),
para ver lo que el escaneo simple no ve (formularios, chats, reservas e idiomas que cargan con JavaScript),
medir la carga y sacar capturas. Guarda los resultados en scan.db (kind='render').
Uso: python render.py   (después de scan.py)
"""
import os, re, sqlite3, statistics, sys, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright, Error as PWError

CHAT = {"tidio": "Chat Tidio", "tawk.to": "Chat Tawk", "intercom": "Intercom", "crisp.chat": "Chat Crisp",
        "hubspot": "HubSpot chat", "drift": "Drift", "zopim": "Chat Zendesk", "livechat": "LiveChat",
        "joinchat": "WhatsApp (Joinchat)", "chatwoot": "Chatwoot", "manychat": "ManyChat"}
BOOKING = {"doctoralia": "Doctoralia", "calendly": "Calendly", "clinic-cloud": "Clinic Cloud", "clinicloud": "Clinic Cloud",
           "reservio": "Reservio", "setmore": "Setmore", "simplybook": "SimplyBook", "acuity": "Acuity",
           "gesden": "Gesden", "dentalink": "Dentalink", "doctolib": "Doctolib", "bookingkit": "Bookingkit"}

JS = r"""() => {
  const q = s => Array.from(document.querySelectorAll(s));
  const vis = e => { const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
                     return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none'; };
  const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource');
  const cta = /(pide|reserva|solicita|pedir)[^\n]{0,25}(cita|hora)|cita (previa|online)|book (an )?appointment/i;
  return {
    lang: document.documentElement.lang || '',
    forms_total: q('form').length,
    forms_visibles: q('form').filter(vis).length,
    iframes: q('iframe').map(f => f.src || '').filter(Boolean),
    tel: q('a[href^="tel:"]').length,
    wa: q('a[href*="wa.me"], a[href*="whatsapp"]').length,
    hreflang: q('a[hreflang], link[hreflang]').map(a => a.getAttribute('hreflang')),
    en_links: q('a[href]').filter(a => /\/en(\/|$)|[?&]lang=en/i.test(a.getAttribute('href')) ||
              /^(english|en|inglés|ingles)$/i.test((a.textContent || '').trim())).length,
    cta: q('a, button').filter(e => cta.test((e.textContent || '').trim()) && vis(e)).length,
    cookie: q('[id*="cookie" i], [class*="cookie" i], [id*="consent" i], [class*="consent" i], [id*="cmp" i]').filter(vis).length,
    load_ms: nav ? Math.round(nav.loadEventEnd) : null,
    bytes: res.reduce((a, e) => a + (e.transferSize || 0), 0) + (nav ? (nav.transferSize || 0) : 0),
    n_res: res.length,
  };
}"""

db = sqlite3.connect("scan.db")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def save(clinic, key, value, url, conf="alta"):
    db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)", (clinic, "render", key, str(value)[:500], url, now(), conf))

def slug(s): return re.sub(r"[^a-z0-9]+", "-", __import__("unicodedata").normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()).strip("-")

def targets():
    bases, pages = {}, {}
    for c, k, key, v, u in db.execute("SELECT clinic,kind,key,value,source_url FROM obs WHERE kind IN ('dato','pagina')"):
        if k == "dato" and key == "url_base": bases[c] = v
        if k == "pagina": pages.setdefault(c, []).append(v)
    return bases, pages

def inspect(browser, device, url, shot=None):
    ctx = browser.new_context(**device, locale="es-ES")
    page = ctx.new_page()
    hosts, errs = set(), [0]
    page.on("request", lambda r: hosts.add(urlparse(r.url).netloc))
    page.on("console", lambda m: errs.__setitem__(0, errs[0] + (m.type == "error")))
    page.goto(url, wait_until="load", timeout=40000)
    page.wait_for_timeout(2500)
    d = page.evaluate(JS)
    if shot:
        os.makedirs(os.path.dirname(shot), exist_ok=True)
        page.screenshot(path=shot, type="jpeg", quality=70)
    ctx.close()
    d["hosts"], d["errs"] = sorted(hosts), errs[0]
    return d

ANNOT = """() => {
 const found = {cta: 0, tel: 0, wa: 0};
 const mk = (el, label) => { const r = el.getBoundingClientRect();
  if (r.width < 8 || r.height < 8 || r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) return false;
  const b = document.createElement('div'); b.style.cssText = `position:fixed;left:${r.left-3}px;top:${r.top-3}px;width:${r.width+6}px;height:${r.height+6}px;border:3px solid #0f9d73;border-radius:8px;z-index:2147483647;pointer-events:none`; document.body.appendChild(b);
  const t = document.createElement('div'); t.textContent = label; t.style.cssText = `position:fixed;left:${Math.max(4, r.left-3)}px;top:${Math.max(0, r.top-24)}px;background:#0f9d73;color:#fff;font:700 12px sans-serif;padding:2px 7px;border-radius:5px;z-index:2147483647;pointer-events:none`; document.body.appendChild(t); return true; };
 for (const a of document.querySelectorAll('a,button')) {
  if (getComputedStyle(a).visibility === 'hidden') continue;
  const tx = (a.innerText || '').trim(), h = (a.getAttribute('href') || '').toLowerCase();
  if (h.startsWith('tel:')) { if (mk(a, 'Teléfono')) found.tel++; }
  else if (h.includes('wa.me') || h.includes('api.whatsapp')) { if (mk(a, 'WhatsApp')) found.wa++; }
  else if (tx.length < 60 && /(pide|reserva|solicita|pedir)[^]{0,25}(cita|hora)|cita (previa|online)|reserva online|book/i.test(tx)) { if (mk(a, 'Pedir cita')) found.cta++; }
 }
 if (!found.cta && !found.tel && !found.wa) { const t = document.createElement('div'); t.textContent = 'Sin botón de cita ni teléfono o WhatsApp pulsables a la vista (sin scroll)';
  t.style.cssText = 'position:fixed;left:8px;right:8px;bottom:10px;background:#b42318;color:#fff;font:700 13px sans-serif;padding:10px 12px;border-radius:8px;z-index:2147483647;text-align:center'; document.body.appendChild(t); }
 return found; }"""

def annotated(browser, device, url, shot):
    ctx = browser.new_context(**device, locale="es-ES"); page = ctx.new_page()
    try:
        page.goto(url, wait_until="load", timeout=40000); page.wait_for_timeout(2500)
        for sel in ("#onetrust-accept-btn-handler", "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll", "button:has-text('Aceptar')"):
            try: page.click(sel, timeout=600); page.wait_for_timeout(300); break
            except Exception: pass
        found = page.evaluate(ANNOT)
        page.screenshot(path=shot, type="jpeg", quality=75)
        return found
    finally: ctx.close()

def main():
    os.makedirs("shots", exist_ok=True)
    bases, pages = targets()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        mobile, desktop = p.devices["iPhone 13"], {"viewport": {"width": 1366, "height": 768}}
        for name, base in bases.items():
            print("→ navegador:", name)
            host = urlparse(base).netloc
            rp = urllib.robotparser.RobotFileParser(urljoin(base, "/robots.txt"))
            try: rp.read()
            except Exception: pass
            if not rp.can_fetch("*", base):
                save(name, "omitido", "robots.txt no permite la lectura", base); continue
            try:
                runs = []
                for i in range(3):
                    runs.append(inspect(browser, mobile, base, shot=f"shots/{slug(name)}-movil.jpg" if i == 0 else None))
                inspect_d = inspect(browser, desktop, base, shot=f"shots/{slug(name)}-escritorio.jpg")
            except PWError as e:
                save(name, "error", str(e).splitlines()[0][:200], base); continue
            try:
                an = annotated(browser, mobile, base, f"shots/{slug(name)}-movil-anotada.jpg")
                save(name, "primer_pantallazo_cta", an["cta"], base, "media"); save(name, "primer_pantallazo_tel", an["tel"], base, "media"); save(name, "primer_pantallazo_wa", an["wa"], base, "media")
            except PWError: pass
            first = runs[0]
            loads = [r["load_ms"] for r in runs if r["load_ms"]]
            if loads: save(name, "carga_s_mediana", round(statistics.median(loads) / 1000, 2), base, "media")
            save(name, "peso_kb", round(first["bytes"] / 1024), base, "media")
            save(name, "peticiones", first["n_res"], base, "media")
            third = [h for h in first["hosts"] if h and not h.endswith(".".join(host.split(".")[-2:]))]
            save(name, "dominios_terceros", len(third), base, "media")
            save(name, "errores_consola", first["errs"], base, "media")
            allh = " ".join(first["hosts"] + first["iframes"]).lower()
            save(name, "widget_chat", ", ".join(sorted({l for s, l in CHAT.items() if s in allh})), base)
            save(name, "widget_reserva", ", ".join(sorted({l for s, l in BOOKING.items() if s in allh})), base)
            save(name, "formularios_visibles", first["forms_visibles"], base)
            save(name, "boton_cita", first["cta"], base)
            save(name, "enlaces_tel", first["tel"], base); save(name, "enlaces_whatsapp", first["wa"], base)
            save(name, "idioma_en", "si" if first["en_links"] or any((h or "").lower().startswith("en") for h in first["hreflang"]) else "no", base)
            save(name, "cookie_banner", "si" if first["cookie"] else "no", base, "media")
            # páginas de contacto/cita: ver si el formulario aparece con JavaScript
            extra = [u for u in pages.get(name, []) if re.search(r"contact|cita|reserv", u, re.I)][:2]
            for u in extra:
                try:
                    d = inspect(browser, mobile, u)
                except PWError:
                    continue
                save(name, "formularios_visibles", d["forms_visibles"], u)
                if d["cta"]: save(name, "boton_cita", d["cta"], u)
                for l in {l for s, l in BOOKING.items() if s in " ".join(d["hosts"] + d["iframes"]).lower()}:
                    save(name, "widget_reserva", l, u)
            db.commit()
        browser.close()
    print("Listo: navegador")

if __name__ == "__main__":
    main()
