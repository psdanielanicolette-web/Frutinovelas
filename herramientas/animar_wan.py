#!/usr/bin/env python3
"""Anima una imagen de escena con el Space gratuito de Wan 2.2 en Hugging Face.

Requiere un token Read de Hugging Face guardado como secreto de red del entorno
(host del Space, cabecera Authorization, valor "Bearer hf_..."); el proxy lo inyecta.
Sin token el Space rechaza la petición (cuota ZeroGPU anónima).

Uso:
  python3 animar_wan.py imagen.png "prompt en inglés" salida.mp4 [segundos]
Después agrega "video": "<salida>.mp4" a la escena en el JSON y vuelve a montar.
"""
import shutil
import sys
import tempfile

from gradio_client import Client, handle_file
from PIL import Image

SPACE = "https://saravutw-wan2-2-i2v-lightning-4-8step-custom.hf.space/"

img, prompt, out = sys.argv[1:4]
seg = float(sys.argv[4]) if len(sys.argv) > 4 else 3.5
tmp = tempfile.mktemp(suffix=".jpg")
Image.open(img).convert("RGB").resize((576, 1024)).save(tmp, quality=92)
c = Client(SPACE, token="hf_" + "x" * 34)  # valor ficticio: el proxy pone el real
r = c.predict(input_image=handle_file(tmp), last_image=None, prompt=prompt, steps=6,
              duration_seconds=seg, api_name="/generate_video")
video = r[0]["video"] if isinstance(r[0], dict) else r[0]
shutil.copy(video, out)
print("Listo:", out)
