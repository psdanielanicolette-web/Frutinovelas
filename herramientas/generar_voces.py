#!/usr/bin/env python3
"""Genera los audios de diálogo de una frutinovela con Piper (gratis, sin conexión).

Uso: python3 generar_voces.py escenas.json carpeta_voces carpeta_salida
"""
import json
import os
import subprocess
import sys

cfg_path, voces_dir, out_dir = sys.argv[1:4]
cfg = json.load(open(cfg_path))
os.makedirs(out_dir, exist_ok=True)
for sc in cfg["escenas"]:
    for i, (quien, texto) in enumerate(sc.get("lineas", [])):
        v = cfg["voces"][quien]
        out = os.path.join(out_dir, f"{sc['id']}_{i}_{quien}.wav")
        subprocess.run(
            ["python3", "-m", "piper", "-m", os.path.join(voces_dir, v["modelo"] + ".onnx"),
             "--length-scale", str(v["length_scale"]), "--sentence-silence", "0.25", "-f", out],
            input=texto.encode(), check=True, capture_output=True)
        print(out)
