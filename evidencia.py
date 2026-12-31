"""Evidence Engine: tipo de evidencia, cobertura de la auditoría y límites de confianza.

La confianza de un hallazgo depende de la calidad y la cantidad de evidencia (cobertura incluida),
no de una valoración libre. La cobertura NO mide la calidad de la clínica."""
import re, sqlite3
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup

TIPOS = {"observada": "Observado directamente", "aportada": "Dato aportado por la clínica", "externa": "Fuente externa",
         "inferencia": "Inferencia del sistema", "hipotesis": "Hipótesis pendiente de validar"}
CONFIANZA = ["alta", "media", "baja", "no verificable"]

# Hallazgos que afirman una AUSENCIA («no se ve…», «no se detecta…»): una lectura parcial no los demuestra.
AUSENCIA = {"cita", "agenda", "en", "trat", "conf", "legal", "cookies", "medicion", "schema", "nap", "rgpd_form", "ooh", "clic", "pantallazo"}

def tipo_evidencia(fuente, texto=""):
    f = (fuente or "").lower()
    if "respuestas.csv" in f or "clínica" in f and "aport" in f: return "aportada"
    if any(x in f for x in ("pagespeed", "google", "openstreetmap", "overpass", "crux")): return "externa"
    if any(x in f for x in ("navegador", "http", "web", "robots", "sitemap", "dns")): return "observada"
    return "inferencia"

def nivel(leidas, detectadas=0):
    n = ("nula" if leidas == 0 else "preliminar" if leidas == 1 else "limitada" if leidas == 2 else "parcial" if leidas < 5 else "suficiente" if leidas < 10 else "amplia")
    if n == "amplia" and detectadas and leidas / detectadas < .6: n = "suficiente"
    return n

AVISO = {"nula": "No se pudo leer ninguna página: no hay diagnóstico.",
         "preliminar": "Diagnóstico preliminar a partir de una sola página; no es concluyente sobre toda la web.",
         "limitada": "Cobertura limitada: solo dos páginas leídas.",
         "parcial": "Cobertura parcial: algunas secciones de la web no se han leído.",
         "suficiente": "Cobertura suficiente para los hallazgos principales.", "amplia": "Cobertura amplia de la web."}

def cobertura(clinica, db="scan.db"):
    c = sqlite3.connect(db)
    pg = c.execute("SELECT url,status,html FROM pages WHERE clinic=? ORDER BY ord", (clinica,)).fetchall()
    leidas = [p for p in pg if str(p[1]).startswith("2")]
    errores = c.execute("SELECT value FROM obs WHERE clinic=? AND kind='error'", (clinica,)).fetchall()
    redir = [e[0] for e in errores if re.search(r"redirect|redirecc", str(e[0]), re.I)]
    bloq = [v for (v,) in c.execute("SELECT value FROM obs WHERE clinic=? AND key='lectura_bloqueada'", (clinica,))]
    forms = {u for (u,) in c.execute("SELECT source_url FROM obs WHERE clinic=? AND kind='observacion' AND key='formulario'", (clinica,))}
    detect = set()
    if pg:
        base = urlparse(pg[0][0]); soup = BeautifulSoup(pg[0][2] or "", "html.parser")
        for a in soup.find_all("a", href=True):
            u = urljoin(pg[0][0], a["href"]).split("#")[0]; p = urlparse(u)
            if p.netloc == base.netloc and not re.search(r"\.(jpg|jpeg|png|gif|webp|pdf|zip|css|js|svg)$", p.path, re.I) and not u.startswith(("mailto:", "tel:")): detect.add(u.rstrip("/"))
    visit = {u.rstrip("/") for u, _, _ in pg}; detect |= visit
    nv = nivel(len(leidas), len(detect))
    no_verif = ["Contenido que se carga con JavaScript tras interactuar (calendarios de reserva, chats).", "Si los formularios y la reserva online funcionan de principio a fin.", "Llamadas, WhatsApp y consultas realmente recibidas."]
    return dict(detectadas=len(detect), visitadas=len(pg), leidas=len(leidas), errores=len(errores), redirecciones=len(redir), bloqueadas=len(bloq),
                formularios=len(forms), nivel=nv, aviso=AVISO[nv], no_verificable=no_verif,
                limita_ausencias=nv in ("nula", "preliminar", "limitada") or bool(redir))

def aplicar_cobertura(fs, cov):
    """Rebaja a «media» los hallazgos de ausencia cuando la lectura es parcial o hubo errores de redirección. Devuelve los modificados."""
    tocados = []
    if not cov["limita_ausencias"]: return tocados
    for x in fs:
        if x["id"] in AUSENCIA and x["conf"] == "alta":
            x["conf"] = "media"; x["cobertura_limita"] = True
            x["ask"] = "Lectura parcial de la web: ¿es correcto esto? " + x["ev"][0][0]; tocados.append(x["id"])
    return tocados

def solicitud_validacion(op):
    """Qué hay que pedir a la clínica para validar una oportunidad (nunca se rellena con cifras inventadas)."""
    if op["estado"] == "calculable": return []
    return list(op.get("faltan") or []) or ["Confirmar con la clínica si lo observado es correcto"]
