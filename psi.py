#!/usr/bin/env python3
"""Mide cada web con Google PageSpeed Insights (Lighthouse, móvil): rendimiento, SEO, accesibilidad y buenas prácticas.
Opcional: variable de entorno PSI_API_KEY para más cuota. Si falla, el informe lo indica y sigue.
"""
import os, sqlite3, time
from datetime import datetime, timezone
import requests

API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
db = sqlite3.connect("scan.db")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def save(clinic, key, value, url, conf="alta"):
    db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?,?)", (clinic, "psi", key, str(value)[:500], url, now(), conf))

def run(url):
    params = [("url", url), ("strategy", "mobile"), ("locale", "es")] + [("category", c) for c in ("performance", "seo", "accessibility", "best-practices")]
    if os.environ.get("PSI_API_KEY"): params.append(("key", os.environ["PSI_API_KEY"]))
    last = ""
    for attempt in range(4):
        r = requests.get(API, params=params, timeout=120)
        if r.status_code == 200: return r.json()
        last = f"HTTP {r.status_code}"
        if r.status_code in (429, 500, 503): time.sleep(30 * (attempt + 1)); continue
        break
    raise RuntimeError(last + (" (sin PSI_API_KEY la cuota compartida suele agotarse: crea una clave gratuita)" if not os.environ.get("PSI_API_KEY") else ""))

for name, base in db.execute("SELECT clinic,value FROM obs WHERE kind='dato' AND key='url_base'").fetchall():
    print("→ PageSpeed:", name)
    try:
        j = run(base)
        lh = j["lighthouseResult"]
        for c, key in (("performance", "performance"), ("seo", "seo"), ("accessibility", "accessibility"), ("best-practices", "best_practices")):
            sc = lh["categories"][c]["score"]
            if sc is not None: save(name, key, round(sc * 100), base)
        a = lh["audits"]
        for k, key, div in (("largest-contentful-paint", "lcp_s", 1000), ("total-blocking-time", "tbt_ms", 1), ("cumulative-layout-shift", "cls", 1)):
            if k in a and a[k].get("numericValue") is not None: save(name, key, round(a[k]["numericValue"] / div, 2), base)
        le = j.get("loadingExperience") or {}
        origen = False
        if not le.get("metrics"): le, origen = j.get("originLoadingExperience") or {}, True
        m = le.get("metrics") or {}
        if le.get("overall_category"):
            save(name, "campo_categoria", le["overall_category"], base)
            save(name, "campo_origen", "si" if origen else "no", base)
            if "LARGEST_CONTENTFUL_PAINT_MS" in m: save(name, "campo_lcp_s", round(m["LARGEST_CONTENTFUL_PAINT_MS"]["percentile"] / 1000, 1), base)
            if "INTERACTION_TO_NEXT_PAINT" in m: save(name, "campo_inp_ms", m["INTERACTION_TO_NEXT_PAINT"]["percentile"], base)
            if "CUMULATIVE_LAYOUT_SHIFT_SCORE" in m: save(name, "campo_cls", round(m["CUMULATIVE_LAYOUT_SHIFT_SCORE"]["percentile"] / 100, 2), base)
        fails = [a[r["id"]]["title"] for r in lh["categories"]["seo"]["auditRefs"] if r["id"] in a and a[r["id"]].get("score") == 0][:3]
        if fails: save(name, "seo_fallos", " | ".join(fails), base)
    except Exception as e:
        save(name, "error", str(e)[:150], base)
    db.commit()
    time.sleep(3)
print("Listo: PageSpeed")
