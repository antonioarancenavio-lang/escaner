"""Catálogo de fichas de solución. Costes y plazos son estimaciones a presupuestar, no precios cerrados."""
SOL = {
 "seguimiento": dict(nombre="Sistema de seguimiento de consultas",
    problema="Consultas que llegan por teléfono, WhatsApp o formulario y no reciben respuesta o seguimiento a tiempo.",
    objetivo="Que ninguna consulta quede sin atender y que cada una tenga un siguiente paso registrado.",
    funcionamiento=["Centraliza las solicitudes de todos los canales en una sola lista.", "Marca las pendientes y las clasifica (cita, presupuesto, información).", "Prepara recordatorios y borradores de respuesta; los envía una persona de la clínica.", "Registra el resultado de cada contacto."],
    tecnologia="Hoja o CRM sencillo con formulario conectado y avisos internos.", integraciones="Formulario web, correo, WhatsApp Business y, si procede, la agenda de la clínica.",
    coste_desarrollo="Incluido en la implantación", coste_implantacion=600, coste_mensual=80, tiempo="2-3 semanas",
    beneficio="Recuperar parte de las consultas que hoy se pierden (cifra con datos de la clínica).",
    riesgos=["Depende de que el equipo registre los contactos.", "Los seguimientos deben respetar el consentimiento del paciente (RGPD y LSSI)."],
    indicadores=["Consultas recibidas y atendidas", "Consultas sin seguimiento", "Tiempo medio de primera respuesta", "Citas reservadas por consulta"]),
 "captacion": dict(nombre="Mejora del proceso de solicitud de cita",
    problema="Fricción entre el momento en que un paciente quiere pedir cita y el momento en que lo consigue.",
    objetivo="Reducir los pasos y el tiempo para pedir cita desde móvil.",
    funcionamiento=["Botón de cita y teléfono visibles en la portada.", "Formulario corto con consentimiento correcto.", "Confirmación automática y medición de cada solicitud."],
    tecnologia="Cambios en la web existente y medición de eventos.", integraciones="Web actual, analítica y agenda online si existe.",
    coste_desarrollo="Incluido en la implantación", coste_implantacion=450, coste_mensual=40, tiempo="1-2 semanas",
    beneficio="Más solicitudes de cita con el mismo tráfico (cifra con datos de la clínica).",
    riesgos=["El efecto debe medirse antes y después; otros factores pueden influir."],
    indicadores=["Solicitudes de cita al mes", "Tasa de solicitud por visita", "Citas reservadas por consulta"]),
 "administrativa": dict(nombre="Automatización administrativa",
    problema="Tareas repetitivas de recepción que consumen tiempo del equipo.",
    objetivo="Liberar tiempo de recepción y ordenar el trabajo diario.",
    funcionamiento=["Clasifica solicitudes entrantes.", "Prepara respuestas para revisión humana.", "Organiza tareas y avisa internamente."],
    tecnologia="Automatizaciones sobre las herramientas actuales.", integraciones="Correo, formularios y agenda.",
    coste_desarrollo="A presupuestar", coste_implantacion=None, coste_mensual=None, tiempo="A definir tras el diagnóstico",
    beneficio="Horas de trabajo liberadas (a medir).", riesgos=["Las comunicaciones externas requieren aprobación humana."],
    indicadores=["Horas semanales de gestión", "Tiempo de respuesta"]),
 "web_tecnica": dict(nombre="Mejoras técnicas de la web",
    problema="Ajustes de velocidad, SEO local, confianza o mantenimiento de la web.", objetivo="Mejorar la experiencia y la visibilidad de la clínica.",
    funcionamiento=["Se aplican los arreglos indicados en cada hallazgo, por orden de prioridad."], tecnologia="La de la web actual.", integraciones="Ninguna adicional.",
    coste_desarrollo="A presupuestar según el alcance", coste_implantacion=None, coste_mensual=None, tiempo="Según hallazgo",
    beneficio="Efecto indirecto en captación; no se cuantifica sin datos de la clínica.", riesgos=["El impacto en ingresos es difícil de aislar."],
    indicadores=["Puntuación de rendimiento", "Posición en búsquedas locales", "Visitas"]),
}
POR_MODELO = {"recuperar_consultas": "seguimiento", "mejorar_captacion": "captacion"}

def para(op):
    return SOL[POR_MODELO[op["modelo"]]] if op.get("modelo") else SOL["web_tecnica"]
