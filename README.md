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

## Panel web (carpeta `panel/`)

Página estática (un solo `index.html`, sin dependencias) que lanza los flujos de GitHub, trae sus resultados y guarda `clinics.csv` / `respuestas.csv` en el repositorio.

**Puesta en marcha**

1. **Pasa el repositorio a privado** (Settings → General → Danger Zone → Change visibility). Los flujos solo copian los resultados a `data/` si el repositorio es privado; en uno público no se guardan datos de clínicas.
2. Despliega `panel/` como sitio estático:
   - **Vercel**: Add New → Project → importa el repositorio → *Root Directory* = `panel` → Framework Preset *Other* → Deploy.
   - Alternativas equivalentes: Cloudflare Pages o Netlify (directorio de publicación `panel`, sin comando de build).
3. Crea un token en GitHub → Settings → Developer settings → Fine-grained tokens:
   - Repository access: *Only select repositories* → este repositorio.
   - Permisos: **Actions: Read and write**, **Contents: Read and write**. Opcionales: **Secrets: Read and write** (guardar claves desde el panel) y **Administration: Read and write** (pasar el repositorio a privado desde el panel).
   - Caducidad: 90 días.
4. Abre el panel → Ajustes → escribe `usuario/repositorio`, pega el token, «Guardar token» y «Probar conexión».

El token vive solo en el navegador (localStorage) y solo se envía a `api.github.com`. Si cambias de dispositivo hay que pegarlo otra vez. Protege el sitio de Vercel con contraseña o con acceso solo para ti si lo vas a dejar público, porque la lista de clínicas se guarda en el navegador.

**Qué hace cada botón**

| Botón | Acción |
|---|---|
| Lanzar búsqueda ahora | Ejecuta `buscar.yml` con ciudad, sector y máximo |
| Traer candidatas | Lee `data/candidatas.csv` y lo deja listo para importar |
| Lanzar análisis ahora | Ejecuta `scan.yml` |
| Traer resultados del último análisis | Lee `data/resumen.json` y rellena puntuación y hallazgo |
| Traer lista / Guardar en GitHub | Lee o escribe `clinics.csv` |
| Guardar en GitHub (Prueba) | Escribe `respuestas.csv` |

## Impacto económico (informe)

- `econ.py`: cálculo determinista (sin IA) de escenarios conservador/probable/optimista, margen de contribución, coste, recuperación y suma sin solapes. Tests: `python -m pytest`.
- `oportunidades.py`: convierte los hallazgos en oportunidades (clase B recuperable o C potencial) con estado *calculable*, *pendiente de datos*, *indirecto* o *sin cuantificar*. No se asigna nunca la clase A (pérdida demostrada): requiere datos documentados de la clínica.
- `supuestos.json`: hipótesis por defecto, todas editables y con su justificación. Solo varía el efecto esperado entre escenarios.
- `datos_clinica.csv`: datos reales de cada clínica (consultas sin seguimiento, solicitudes web, conversión %, margen por tratamiento, costes). Con ellos, la oportunidad pasa a *calculable* y el informe de cliente muestra la cifra. Sin ellos, el cliente solo ve qué datos hacen falta; las hipótesis salen solo en la versión interna.

## Informe comercial, simulador, implantación y medición

- `reports/comercial/<slug>.html` (y PDF): informe de 3 páginas para la dirección (resumen ejecutivo, oportunidades económicas, plan de mejora). El informe técnico queda como anexo. Las cifras solo aparecen con datos reales de la clínica.
- `soluciones.py`: fichas de solución (seguimiento de consultas, mejora de la solicitud de cita, automatización administrativa, mejoras técnicas) con costes y plazos como estimaciones.
- `reports/simulador.html`: simulador con la misma fórmula que `econ.py` (hay un test de paridad) y escenarios guardables.
- `implantacion.py` (`data/implantaciones.json`): los 10 estados en orden. No se implanta sin aprobación registrada y las acciones externas exigen autorización explícita.
- `medicion.py` (`data/mediciones.json`): situación inicial frente a resultado. El margen es «asociado a la mejora», no atribuido, y la confianza baja si faltan meses de datos o factores externos por revisar.
- `reports/dashboard.html`: separa el potencial estimado del resultado medido.
- Los tests (`python -m pytest`) se ejecutan al inicio de cada análisis.

## Solicitud de datos a la clínica

`reports/solicitud-datos/<slug>.html` (y PDF): hoja de una página con los datos mensuales agregados que hacen falta (consultas, fuera de horario, sin respuesta, sin seguimiento, citas, tratamientos aceptados, margen por tratamiento, coste). Sin datos de pacientes. Lo que te entregue la clínica se anota en `datos_clinica.csv` (una fila por clínica); con ello la oportunidad pasa a «calculable». Si hay consultas recibidas y tratamientos aceptados, la conversión se deriva y se marca como derivada.

**Puesta en marcha desde el panel.** La pestaña Resumen comprueba sola la conexión, si el repositorio es privado, las claves de Google, la lista de clínicas, el último análisis y los resultados, y ofrece el botón para arreglar cada punto (pasar a privado, guardar claves cifradas con la clave pública del repositorio, lanzar el análisis). `panel/sodium.js` es libsodium empaquetado (se carga solo al guardar una clave). Informes también abre el informe comercial, la solicitud de datos, el simulador y el dashboard sin descargar nada.

## Acceso sencillo desde el móvil (contraseña en lugar de token)

El panel funciona con una **contraseña**. El token de GitHub no sale de Vercel: vive en una variable de entorno y el panel habla con `api/gh.js`, un proxy que solo permite las operaciones que usa el panel (leer `data/`, guardar `clinics.csv`, `respuestas.csv` y `data/*`, lanzar `scan.yml` y `buscar.yml`, guardar dos claves y pasar el repositorio a privado). No puede tocar código ni flujos de trabajo.

Configuración (una vez, 3 minutos):
1. Crea el token de GitHub (fine-grained, solo este repositorio; Actions y Contents en lectura y escritura; opcionalmente Secrets y Administration).
2. En Vercel → tu proyecto → Settings → Environment Variables añade `GITHUB_TOKEN` (el token) y `PANEL_PASSWORD` (una contraseña larga que elijas). Opcional: `GITHUB_REPO` si el repositorio no es `antonioarancenavio-lang/escaner`.
3. Deployments → Redeploy.
4. En el móvil abre la dirección, escribe la contraseña una vez y elige «Añadir a pantalla de inicio».

Si la función `api/` no está disponible (por ejemplo, en local), el panel sigue admitiendo pegar el token en Ajustes. `panel/api/gh.js` es una copia de `api/gh.js` (un test comprueba que son idénticas) para que funcione tanto con la raíz del repositorio como con `panel` como directorio raíz.
