---
name: frutinovela
description: Crea una frutinovela completa (telenovela corta y vertical con frutas antropomórficas 3D estilo Pixar) a partir de un tema: guion con desarrollo, conflicto y desenlace, personajes consistentes y generación del video en Higgsfield o Canva. Úsala cuando el usuario pida una frutinovela, un guion de frutas dramático o un video de frutas para TikTok/Reels.
---

# Frutinovela

Una frutinovela es una telenovela corta (60–120 s) en formato vertical 9:16 para TikTok, Reels y Shorts.
Los personajes son frutas antropomórficas en 3D estilo Pixar, con ropa humana, ojos y boca expresivos.
El tono es de telenovela exagerada (zooms dramáticos, "¡tan tan taaan!", lágrimas, música intensa),
pero suele tratar un tema serio (relaciones tóxicas, narcisismo, infidelidad, autoestima) y cierra con una lección.

## Flujo de trabajo

1. **Entender el tema.** Pregunta solo lo que falte: tema y conductas a mostrar, personajes (qué fruta es cada quien),
   acento de las voces (por defecto español latino neutro) y si quieren diálogo con voces o solo narradora.
2. **Escribir el guion** en `guiones/<slug>.md` con esta estructura:
   - Tabla de personajes con descripción visual fija (fruta, color, ropa, accesorios, rasgos). Esta descripción
     se copia igual en todos los prompts para mantener la consistencia.
   - **Acto I – Desarrollo**, **Acto II – Conflicto**, **Acto III – Desenlace**: 9–12 escenas de 5–10 s.
   - Cada escena: título, duración, lugar, acción, diálogo (máx. 3 palabras por segundo) y un
     **prompt visual en inglés** listo para el generador.
   - Cierre con un texto en pantalla con la lección y `#Frutinovela`.
   - Si el tema es psicológico, agrega una tabla glosario: conducta → escena → cómo se ve.
3. **Crear los personajes primero** (una imagen de cuerpo completo por personaje, fondo gris liso, 9:16,
   sin texto) y guardarlos en `assets/<slug>/`, con un `higgsfield-ids.md` o los IDs de Canva.
   Mostrarlos al usuario antes de gastar en video.
4. **Generar el video** por clips (uno por acto o por escena) usando los personajes como referencia,
   y entregar los clips en orden.

## Herramientas y costos (verificar siempre antes de gastar)

- **Higgsfield** (conector completo `mcp__Higgsfield__*`):
  - Llamar `get_memory` una vez y `balance` antes de generar.
  - Cotizar con `estimate_image_cost` / `estimate_video_cost` y decir el costo al usuario antes de generar.
  - Imágenes: `generate_image_batch` con `model: auto`, `use_case: characters` (≈1 crédito c/u).
  - Video: `seedance_2_6` (modelo por defecto, acepta `image_references` de los personajes, ≈105 créditos por 15 s).
    Modelos más baratos: `grok_video_v15_lite` (solo `start_image`), `minimax_hailuo`.
  - **El plan gratis de Higgsfield NO permite generar video** (error "Requires basic plan or higher")
    y solo admite 1 generación a la vez: enviar las imágenes de una en una.
- **Canva** (`mcp__Canva__*`):
  - Subir los personajes con `create-upload-url` + POST de bytes crudos → `mediaId`, y usarlos como
    `reference_images` con `source.kind: canva_asset`.
  - `get-video-production-guide` con `production_guide_id: generic`. Clips de 5–15 s (h3max) o hasta 30 s (seedance,
    requiere plan que lo permita y el aviso de límite de IA textual antes de la primera llamada).
  - Máximo 40 palabras habladas por clip y la última línea debe terminar 3 s antes del final.

## Ruta 100% gratis (probada y recomendada sin plan de video)

1. Imágenes de escenas: Higgsfield plan gratis (`seedream_5_5`, ≈1 crédito c/u, con los personajes como
   `image_references`) u otro generador gratis. Guardarlas en `assets/<slug>/escena-XX-nombre.png`.
2. Escribir `herramientas/<slug>.json` siguiendo `herramientas/el-banano-del-espejo.json`
   (imagen, zoom, foco, líneas por personaje y efectos: `acto`, `sacudir`, `rojo`, `frio`, `oscuro`,
   `tantan`, `notificaciones`, `palabras`, `final`).
3. Voces con `edge-tts` (gratis y fluidas): `python3 herramientas/generar_voces.py <json> voices audio`.
   Voces: hombres `es-MX-JorgeNeural` (rate -4%, pitch -6Hz), mujeres `es-MX-DaliaNeural`, narradora
   `es-CO-SalomeNeural` (rate -12%). En la nube, añade el CA del proxy (/root/.ccr/ca-bundle.crt) al
   `cacert.pem` de certifi o edge-tts falla por SSL. Recorta silencios con `silenceremove` de ffmpeg.
   Piper queda como respaldo sin conexión (suena robótico).
4. Montaje: `python3 herramientas/montar_frutinovela.py <json> assets/<slug> audio videos/<slug>.mp4`
   (música original sintetizada, subtítulos, títulos de acto, zooms; tarda ~1,5× la duración).
5. Revisar fotogramas con ffmpeg antes de entregar, y entregar también
   `guiones/<slug>-kit-animacion.md` con prompts para animar escenas en Google Flow, Dreamina o PixVerse
   (créditos diarios gratis) y reemplazarlas en CapCut.

## Reglas

- Nunca inventes créditos gratis ni intentes saltarte los límites de un plan: si no alcanza, dilo y ofrece alternativas.
- No recrees personajes, nombres ni estética de frutinovelas o canales existentes: crea personajes originales.
- Pide aprobación antes de cada generación que gaste créditos o límite de IA.
- Guarda guion y assets en el repositorio y haz commit en la rama de trabajo.
