#!/usr/bin/env python3
"""Genera los audios de diálogo de una frutinovela con voces gratuitas.

Motores:
  - "edge":  voces neuronales de Microsoft Edge (gratis, muy fluidas; requiere internet).
             pip install edge-tts
  - "piper": Piper (gratis, sin conexión, más robótico).  pip install piper-tts

Cada voz del JSON define "motor" y sus parámetros, p. ej.:
  "bruno": {"motor": "edge", "voz": "es-MX-JorgeNeural", "rate": "-4%", "pitch": "-6Hz"}
  "bruno": {"motor": "piper", "modelo": "es_MX-ald-medium", "length_scale": 1.0}

Uso: python3 generar_voces.py escenas.json carpeta_voces_piper carpeta_salida
"""
import json
import os
import subprocess
import sys
import tempfile

cfg_path, voces_dir, out_dir = sys.argv[1:4]
cfg = json.load(open(cfg_path))
os.makedirs(out_dir, exist_ok=True)


def edge(texto, v, out):
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        mp3 = tmp.name
    cmd = ["edge-tts", "--voice", v["voz"], "--text", texto, "--write-media", mp3]
    if v.get("rate"):
        cmd.append(f"--rate={v['rate']}")
    if v.get("pitch"):
        cmd.append(f"--pitch={v['pitch']}")
    for intento in range(4):
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0 and os.path.getsize(mp3) > 0:
            break
    else:
        raise RuntimeError(r.stderr.decode()[-500:])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-ac", "1", "-ar", "22050", out], check=True)
    os.remove(mp3)


def piper(texto, v, out):
    subprocess.run(
        ["python3", "-m", "piper", "-m", os.path.join(voces_dir, v["modelo"] + ".onnx"),
         "--length-scale", str(v.get("length_scale", 1.0)), "--sentence-silence", "0.25", "-f", out],
        input=texto.encode(), check=True, capture_output=True)


for sc in cfg["escenas"]:
    for i, (quien, texto) in enumerate(sc.get("lineas", [])):
        v = cfg["voces"][quien]
        out = os.path.join(out_dir, f"{sc['id']}_{i}_{quien}.wav")
        (edge if v.get("motor", "piper") == "edge" else piper)(texto, v, out)
        print(out)
