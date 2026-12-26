# Herramientas gratis para montar frutinovelas

Este flujo hace el video completo sin pagar suscripciones de video con IA:

1. **Imágenes**: una por escena (Higgsfield plan gratis ≈1 crédito c/u, o cualquier generador de imágenes gratis).
   Guárdalas en `assets/<slug>/` con los nombres que indica el JSON de escenas.
2. **Voces**: voces neuronales de Microsoft Edge con `edge-tts` (gratis y fluidas; Bruno = es-MX-JorgeNeural,
   Manuela = es-MX-DaliaNeural, narradora = es-CO-SalomeNeural). Alternativa sin conexión: Piper (más robótica).
3. **Música y efectos**: sintetizados por el propio script (música original, sin derechos de autor).
4. **Montaje**: `montar_frutinovela.py` (Python + Pillow + NumPy + ffmpeg).

## Instalar

```bash
pip install edge-tts piper-tts pillow numpy
sudo apt install ffmpeg
mkdir -p voices && cd voices
for v in es/es_MX/ald/medium/es_MX-ald-medium es/es_MX/claude/high/es_MX-claude-high; do
  n=$(basename $v)
  curl -LO "https://huggingface.co/rhasspy/piper-voices/resolve/main/$v.onnx"
  curl -LO "https://huggingface.co/rhasspy/piper-voices/resolve/main/$v.onnx.json"
done
```

## Generar las voces

Cada línea del JSON se guarda como `<id_escena>_<n>_<personaje>.wav`:

```bash
python3 generar_voces.py el-banano-del-espejo.json voices audio
```

## Montar el video

```bash
python3 montar_frutinovela.py el-banano-del-espejo.json ../assets/el-banano-del-espejo audio salida.mp4
```

El JSON define por escena: imagen, zoom inicial/final, punto de foco, diálogos, títulos de acto y efectos
(`sacudir`, `rojo`, `frio`, `oscuro`, `tantan`, `notificaciones`, `palabras`, `final`).

## Novedades v2

- La cámara sigue a quien habla: en el JSON, `caras` indica la posición (0–1) de la cara de cada
  personaje en cada imagen.
- El encuadre "rebota" con la energía de la voz.
- Subtítulos tipo karaoke: cada palabra se ilumina con el color del personaje.
- Clips animados opcionales: agrega `"video": "escena-07.mp4"` a una escena y el montador usa el clip
  (en ida y vuelta) en lugar de la imagen fija. Los clips se generan con `herramientas/animar_wan.py`
  (Wan 2.2 en Hugging Face, gratis con un token Read guardado como secreto de red).
