"""Gestión de implantaciones. Archivo: data/implantaciones.json (repositorio privado).
Reglas: los estados avanzan en orden; no se pasa a 'En implantación' sin aprobación registrada;
las acciones externas (enviar mensajes, tocar sistemas del cliente) exigen una autorización explícita."""
import json, os, datetime as dt, sys

ESTADOS = ["Oportunidad detectada", "Oportunidad validada", "Propuesta preparada", "Pendiente de aprobación", "Aprobada",
           "En implantación", "En pruebas", "Activa", "En seguimiento", "Finalizada"]
PATH = "data/implantaciones.json"

class Bloqueado(Exception): pass

def hoy(): return dt.date.today().isoformat()

def cargar(path=PATH):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []

def guardar(data, path=PATH):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def crear(data, clinica, oportunidad, solucion, responsable="", inicio="", prevista=""):
    p = dict(id=f"imp-{len(data) + 1:03d}", clinica=clinica, oportunidad=oportunidad, solucion=solucion, responsable=responsable,
             inicio=inicio, prevista=prevista, estado=ESTADOS[0], tareas=[], costes=[], incidencias=[], resultados=[],
             aprobacion=None, autorizaciones=[], historial=[dict(fecha=hoy(), estado=ESTADOS[0])])
    data.append(p); return p

def buscar(data, pid):
    for p in data:
        if p["id"] == pid: return p
    raise KeyError(pid)

def aprobar(p, quien, alcance, presupuesto):
    if not quien or not alcance: raise Bloqueado("La aprobación necesita nombre de quien aprueba y alcance.")
    p["aprobacion"] = dict(por=quien, fecha=hoy(), alcance=alcance, presupuesto=presupuesto)

def autorizar(p, accion, quien):
    """Permite una acción externa concreta (p. ej. 'enviar recordatorios por correo')."""
    if not p["aprobacion"]: raise Bloqueado("Aprueba primero la implantación.")
    p["autorizaciones"].append(dict(accion=accion, por=quien, fecha=hoy()))

def accion_externa(p, accion):
    """Llamar antes de cualquier acción con efecto fuera del sistema. Lanza Bloqueado si no está autorizada."""
    if not any(a["accion"] == accion for a in p["autorizaciones"]):
        raise Bloqueado(f"Acción externa no autorizada: {accion!r}. Requiere autorización explícita.")
    return True

def avanzar(p, nuevo=None):
    i = ESTADOS.index(p["estado"]); destino = nuevo or (ESTADOS[i + 1] if i + 1 < len(ESTADOS) else None)
    if destino is None: raise Bloqueado("Ya está finalizada.")
    if ESTADOS.index(destino) != i + 1: raise Bloqueado(f"Solo se puede pasar a «{ESTADOS[i + 1]}» desde «{p['estado']}».")
    if ESTADOS.index(destino) >= ESTADOS.index("En implantación") and not p["aprobacion"]:
        raise Bloqueado("No se puede implantar sin aprobación registrada.")
    if destino == "Activa" and any(t["estado"] != "hecha" for t in p["tareas"]):
        raise Bloqueado("Hay tareas sin terminar.")
    p["estado"] = destino; p["historial"].append(dict(fecha=hoy(), estado=destino)); return destino

def tarea(p, texto, responsable="", fecha=""): p["tareas"].append(dict(texto=texto, responsable=responsable, fecha=fecha, estado="pendiente"))
def coste(p, concepto, importe, recurrente=False): p["costes"].append(dict(concepto=concepto, importe=float(importe), recurrente=recurrente, fecha=hoy()))
def incidencia(p, texto): p["incidencias"].append(dict(texto=texto, fecha=hoy(), resuelta=False))
def resultado(p, texto): p["resultados"].append(dict(texto=texto, fecha=hoy()))

def coste_total(p, meses=1):
    return sum(c["importe"] * (meses if c["recurrente"] else 1) for c in p["costes"])

if __name__ == "__main__":
    d = cargar(); print(f"{len(d)} implantaciones")
    for p in d: print(p["id"], p["clinica"], "-", p["estado"], f"({len(p['tareas'])} tareas)")
