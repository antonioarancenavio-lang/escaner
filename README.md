# escaner

Genera automáticamente un informe de oportunidades digitales por clínica (HTML + PDF) a partir de señales públicas de su web.

## Uso
GitHub → **Actions → Escanear clínicas → Run workflow**. Al terminar, descarga el artefacto `informes-clinicas` (carpetas `reports/` y `shots/`, y `scan.db`).

Pasos: `scan.py` (HTML, sitemap, SSL) → `deep.py` (datos estructurados, enlaces rotos, legal, confianza, correo, cobertura de tratamientos) → `render.py` (Chromium: carga, formularios, chat, reserva, capturas) → `psi.py` (PageSpeed) → `places.py` (Google Places) → `informe.py` (informe cliente + interno) → `topdf.py` (PDF).

## Opcional (Settings → Secrets → Actions)
- `PSI_API_KEY`: clave de PageSpeed Insights.
- `GOOGLE_PLACES_KEY`: clave de Places API (New).

## Prueba de respuesta
Rellena `respuestas.csv` (`clinica,canal,enviado,respondido,idioma,resolvio`, fechas `YYYY-MM-DD HH:MM`) y el informe incluirá el tiempo de respuesta real.

## Notas
- Respeta robots.txt, 2 s entre peticiones. Los informes son borradores: revisa los hallazgos de confianza media/baja antes de compartirlos.

## Automatización
- Se ejecuta solo el día 1 de cada mes (y a mano cuando quieras). Guarda la puntuación en `history/` y genera `reports/cambios.md` con lo que ha mejorado o empeorado.
- `outreach.py` crea `reports/orden-contacto.md` y un guion por clínica con su hallazgo principal. No envía nada.
- `discover.py "clínica dental" "Murcia"` (con `GOOGLE_PLACES_KEY`) deja clínicas nuevas en `candidatas.csv`.

## Búsqueda automática de URLs
**Actions → Buscar clínicas**: busca dentistas de la ciudad en OpenStreetMap (y Google Maps si hay `GOOGLE_PLACES_KEY`), verifica cada web (abre, sin bucles, título coherente) y deja `candidatas.csv`. Con la casilla "Añadir" se añaden a `clinics.csv` solo las verificadas. También revisa las URLs que ya están en `clinics.csv`.

## Dos versiones del informe
- `reports/<negocio>.html|pdf`: **cliente**. Solo hallazgos de confianza alta; lo dudoso va como preguntas en «Por confirmar con vosotros». Incluye resumen, prioridades, hallazgos con evidencia y cómo arreglarlos, plan de 30 días y calculadora con tres escenarios.
- `reports/interno/<negocio>.html|pdf`: **interno**. Todo, con notas de venta, objeciones y la lista de comprobaciones manuales. No se envía.
