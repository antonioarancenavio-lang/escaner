#!/usr/bin/env python3
"""Convierte cada informe HTML de reports/ en PDF (A4)."""
import glob, os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for path in sorted(glob.glob("reports/*.html") + glob.glob("reports/interno/*.html") + glob.glob("reports/comercial/*.html") + glob.glob("reports/solicitud-datos/*.html")):
        if path.endswith(("index.html", "simulador.html", "dashboard.html")): continue
        page = b.new_page()
        page.goto("file://" + os.path.abspath(path)); page.wait_for_timeout(300)
        page.pdf(path=path[:-5] + ".pdf", format="A4", print_background=True)
        page.close(); print("pdf:", path[:-5] + ".pdf")
    b.close()
