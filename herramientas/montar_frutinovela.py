#!/usr/bin/env python3
"""Monta una frutinovela "estilo cómic animado" 100% con herramientas gratuitas.

Entradas:
  - un JSON de escenas (ver herramientas/el-banano-del-espejo.json)
  - una carpeta con las imágenes de las escenas
  - una carpeta con los audios de los diálogos (generados con Piper:
    <id_escena>_<n>_<personaje>.wav)

Salida: MP4 vertical 1080x1920 a 30 fps con movimiento de cámara, subtítulos,
música dramática original sintetizada y efectos de telenovela.

Uso:
  python3 montar_frutinovela.py escenas.json carpeta_imagenes carpeta_audio salida.mp4
"""
import json
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 22050
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FONT_SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
FONT_ITAL = "/usr/share/fonts/opentype/inter/Inter-BoldItalic.otf"
COLORES = {"bruno": (255, 214, 10), "manuela": (255, 92, 92), "narradora": (235, 235, 235)}
NOMBRES = {"bruno": "BRUNO", "manuela": "MANUELA", "narradora": "NARRADORA"}

LEAD, GAP, TAIL, ACT_CARD, XFADE = 0.5, 0.35, 0.7, 1.7, 0.35
CARAS = {}  # imagen -> {personaje: [x, y]} (posición de la cara, 0-1), se lee del JSON


# ---------------------------------------------------------------- audio utils
def leer_wav(path):
    with wave.open(path) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        sr = w.getframerate()
    if sr != SR:
        idx = np.linspace(0, len(data) - 1, int(len(data) * SR / sr))
        data = np.interp(idx, np.arange(len(data)), data)
    return data


def env(n, a, r):
    e = np.ones(n)
    a, r = int(a * SR), int(r * SR)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def lowpass(x, k):
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([np.zeros(k), x, np.zeros(k)]))
    y = (c[k:] - c[:-k]) / k
    off = k // 2
    return y[off:off + len(x)]


def saw(freq, n, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in (-detune, 0, detune):
        f = freq * (1 + d)
        out += 2 * ((t * f) % 1) - 1
    return out / 3


def nota(m):
    return 440 * 2 ** ((m - 69) / 12)


def pad(acorde, dur, gain=0.12):
    n = int(dur * SR)
    x = sum(saw(nota(m), n, 0.004) for m in acorde) / len(acorde)
    x = lowpass(x, 18)
    return x * env(n, 0.8, 1.0) * gain


def golpe(m, dur=0.55, gain=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(saw(nota(m + o), n, 0.01) for o in (0, 12, 7)) / 3
    x = lowpass(x, 6) + 0.6 * np.sin(2 * np.pi * nota(m - 12) * t)
    return x * np.exp(-t * 3.2) * gain


def tan_tan_tan():
    out = np.zeros(int(2.6 * SR))
    for i, (m, d) in enumerate([(50, 0.55), (50, 0.55), (49, 1.3)]):
        g = golpe(m, d, 0.55 if i < 2 else 0.7)
        s = int(i * 0.6 * SR)
        out[s:s + len(g)] += g
    return out


def whoosh(dur=0.9, gain=0.25):
    n = int(dur * SR)
    x = np.random.randn(n)
    out = np.zeros(n)
    for i in range(0, n, 512):
        k = int(2 + 40 * (1 - i / n))
        seg = lowpass(x[i:i + 512], k)
        out[i:i + len(seg)] = seg
    return out * np.sin(np.linspace(0, np.pi, n)) * gain


def trueno(dur=2.5, gain=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = lowpass(np.random.randn(n), 60) * 6
    return x * np.exp(-t * 1.6) * gain


def eco(x, delay=0.18, fb=0.35, rep=3):
    out = np.concatenate([x, np.zeros(int(delay * SR * rep))])
    for i in range(1, rep + 1):
        s = int(delay * SR * i)
        out[s:s + len(x)] += x * fb ** i
    return out


# ---------------------------------------------------------------- timeline
def construir_timeline(cfg, audio_dir):
    t = 0.0
    escenas = []
    for sc in cfg["escenas"]:
        item = dict(sc)
        item["inicio"] = t
        cursor = LEAD + (ACT_CARD if sc.get("acto") else 0)
        lineas = []
        for i, (quien, texto) in enumerate(sc.get("lineas", [])):
            path = os.path.join(audio_dir, f"{sc['id']}_{i}_{quien}.wav")
            a = leer_wav(path)
            if cfg["voces"][quien].get("eco"):
                a = eco(a)
            dur = len(a) / SR
            hop = SR // FPS
            rms = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) for i in range(0, max(1, len(a) - hop), hop)] or [0.0])
            rms = rms / (rms.max() + 1e-9)
            lineas.append({"quien": quien, "texto": texto, "t0": t + cursor, "t1": t + cursor + dur, "audio": a, "env": rms})
            cursor += dur + GAP
        if sc.get("tipo") == "titulo":
            cursor = sc["duracion"]
        else:
            cursor += TAIL
        if sc.get("tantan"):
            item["tantan_t"] = t + cursor - 0.2
            cursor += 2.4
        if sc.get("extra") == "palabras":
            cursor = max(cursor, LEAD + ACT_CARD + 5.2)
        if sc.get("final"):
            item["final_t"] = t + cursor - 0.3
            cursor += 4.0
        item["lineas"] = lineas
        item["dur"] = cursor
        t += cursor
        escenas.append(item)
    return escenas, t


# ---------------------------------------------------------------- music + mix
def mezclar_audio(escenas, total, cfg):
    n = int((total + 1) * SR)
    voz = np.zeros(n)
    sfx = np.zeros(n)
    musica = np.zeros(n)

    def put(buf, x, t, g=1.0):
        s = int(t * SR)
        e = min(n, s + len(x))
        buf[s:e] += x[: e - s] * g

    for sc in escenas:
        for ln in sc["lineas"]:
            put(voz, ln["audio"], ln["t0"], 0.95)
        if sc.get("acto") or sc.get("tipo") == "titulo":
            put(sfx, whoosh(), sc["inicio"] + 0.05)
        if sc.get("tantan_t"):
            put(sfx, tan_tan_tan(), sc["tantan_t"])
        if sc.get("rojo"):
            put(sfx, trueno(), sc["inicio"] + 0.2)
            put(sfx, golpe(45, 1.2, 0.5), sc["lineas"][0]["t0"] - 0.05)
        if sc.get("extra") == "palabras":
            for k in range(4):
                put(sfx, golpe(57 - k, 0.4, 0.22), sc["inicio"] + LEAD + ACT_CARD + k * 1.1)

    # música: romántica en el acto I, tensa en el II, esperanzadora en el III
    secciones = []
    for sc in escenas:
        if sc.get("acto", "").startswith("ACTO I ") or sc.get("tipo") == "titulo":
            secciones.append((sc["inicio"], "romantica"))
        elif sc.get("acto", "").startswith("ACTO II "):
            secciones.append((sc["inicio"], "tension"))
        elif sc.get("acto", "").startswith("ACTO III"):
            secciones.append((sc["inicio"], "esperanza"))
    secciones.append((total + 1, None))
    progresiones = {
        "romantica": [(60, 64, 67, 72), (57, 60, 64, 69), (53, 57, 60, 65), (55, 59, 62, 67)],
        "tension": [(57, 60, 64), (53, 57, 60), (50, 53, 57), (52, 56, 59)],
        "esperanza": [(53, 57, 60, 65), (55, 59, 62, 67), (57, 60, 64, 69), (60, 64, 67, 72)],
    }
    for (t0, tipo), (t1, _) in zip(secciones, secciones[1:]):
        acordes = progresiones[tipo]
        t, i = t0, 0
        while t < t1:
            d = min(3.0, t1 - t + 0.8)
            put(musica, pad(acordes[i % 4], d + 0.8, 0.10 if tipo != "tension" else 0.12), t)
            if tipo == "tension":
                tt = np.arange(int(d * SR)) / SR
                pulso = np.sin(2 * np.pi * nota(33) * tt) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 1.6 * tt))) * 0.10
                put(musica, pulso * env(len(pulso), 0.05, 0.3), t)
            t += 3.0
            i += 1

    # ducking: bajar música cuando hay voz
    vol = lowpass(np.abs(voz), 2000)
    duck = 1 - 0.6 * np.clip(vol / (vol.max() + 1e-9) * 4, 0, 1)
    mix = voz + sfx * 0.9 + musica * duck
    mix *= env(len(mix), 0.3, 2.0)
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    return (mix * 32767).astype(np.int16)


# ---------------------------------------------------------------- video
def cargar_base(path):
    im = Image.open(path).convert("RGB")
    esc = max(W / im.width, H / im.height) * 1.0
    big = im.resize((int(im.width * esc * 1.7), int(im.height * esc * 1.7)), Image.LANCZOS)
    return big


def encuadre(base, z, fx, fy, dx=0, dy=0):
    bw, bh = base.size
    cw, ch = bw / z, bh / z
    # el recorte mantiene 9:16 sobre la imagen ampliada
    ratio = W / H
    if cw / ch > ratio:
        cw = ch * ratio
    else:
        ch = cw / ratio
    cx = min(max(fx * bw + dx, cw / 2), bw - cw / 2)
    cy = min(max(fy * bh + dy, ch / 2), bh - ch / 2)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return base.resize((W, H), Image.BILINEAR, box=box)


def suave(p):
    return p * p * (3 - 2 * p)


def fuente(path, size):
    return ImageFont.truetype(path, size)


F_SUB = fuente(FONT_BOLD, 54)
F_NOMBRE = fuente(FONT_SEMI, 34)
F_ACTO = fuente(FONT_BOLD, 70)
F_TIT = fuente(FONT_BOLD, 108)
F_TIT2 = fuente(FONT_ITAL, 56)
F_PAL = fuente(FONT_BOLD, 92)
F_FINAL = fuente(FONT_BOLD, 66)
F_BURBUJA = fuente(FONT_SEMI, 38)


def envolver(draw, texto, font, ancho):
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= ancho:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def texto_centrado(draw, y, lineas, font, fill, stroke=6, alpha=255, interl=1.18):
    size = font.size
    for i, ln in enumerate(lineas):
        w = draw.textlength(ln, font=font)
        draw.text(((W - w) / 2, y + i * size * interl), ln, font=font, fill=fill + (alpha,),
                  stroke_width=stroke, stroke_fill=(0, 0, 0, alpha))


F_KAR = fuente(FONT_BOLD, 64)


def subtitulo_karaoke(d, ln, t):
    """Subtítulo estilo TikTok: cada palabra se ilumina con el color del personaje al pronunciarse."""
    col = COLORES[ln["quien"]]
    lineas = envolver(d, ln["texto"], F_KAR, 940)
    palabras = ln["texto"].split()
    total = sum(len(p) + 1 for p in palabras)
    prog = (t - ln["t0"]) / max(0.1, ln["t1"] - ln["t0"]) * total
    y0 = 1400 - max(0, len(lineas) - 3) * 70
    nombre = NOMBRES[ln["quien"]]
    wn = d.textlength(nombre, font=F_NOMBRE)
    d.rounded_rectangle([(W - wn) / 2 - 22, y0 - 66, (W + wn) / 2 + 22, y0 - 14], 24, fill=col + (235,))
    d.text(((W - wn) / 2, y0 - 62), nombre, font=F_NOMBRE, fill=(20, 20, 20, 255))
    acum = 0
    esp = d.textlength(" ", font=F_KAR)
    for i, linea in enumerate(lineas):
        ws = linea.split()
        ancho = d.textlength(linea, font=F_KAR)
        x = (W - ancho) / 2
        y = y0 + i * F_KAR.size * 1.2
        for w_ in ws:
            dicha = acum <= prog
            actual = acum <= prog < acum + len(w_) + 1
            fill = col if dicha else (255, 255, 255)
            dy = -6 if actual else 0
            d.text((x, y + dy), w_, font=F_KAR, fill=fill + (255,), stroke_width=7, stroke_fill=(0, 0, 0, 255))
            x += d.textlength(w_, font=F_KAR) + esp
            acum += len(w_) + 1


def capa_texto(t, sc, escena_t0):
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    rel = t - escena_t0

    if sc.get("tipo") == "titulo":
        a = int(255 * min(1, rel / 0.6))
        texto_centrado(d, 760, ["EL BANANO", "DEL ESPEJO"], F_TIT, (255, 214, 10), 8, a)
        texto_centrado(d, 1040, ["Una frutinovela"], F_TIT2, (255, 255, 255), 5, a)
        return capa

    if sc.get("acto") and rel < LEAD + ACT_CARD:
        p = rel / (LEAD + ACT_CARD)
        a = int(255 * min(1, p * 5, (1 - p) * 5))
        d.rectangle([0, 820, W, 1040], fill=(0, 0, 0, int(a * 0.55)))
        num, nombre = sc["acto"].split(" · ")
        texto_centrado(d, 840, [num], F_NOMBRE, (255, 214, 10), 3, a)
        texto_centrado(d, 900, envolver(d, nombre, F_ACTO, 980), F_ACTO, (255, 255, 255), 6, a)

    if sc.get("extra") == "notificaciones":
        msgs = ["Buenos días mi reina", "Te extraño", "¿Dónde estás?", "Eres mi todo", "No puedo vivir sin ti", "+99 mensajes nuevos"]
        for k, m in enumerate(msgs):
            tk = LEAD + k * 0.55
            if rel > tk:
                a = int(255 * min(1, (rel - tk) / 0.2))
                y = 140 + k * 112
                x = 90 + (k % 2) * 90
                w = d.textlength(m, font=F_BURBUJA) + 60
                col = (37, 211, 102) if k < 5 else (255, 59, 48)
                d.rounded_rectangle([x, y, x + w, y + 84], 40, fill=col + (int(a * 0.95),))
                d.text((x + 30, y + 18), m, font=F_BURBUJA, fill=(255, 255, 255, a))

    if sc.get("extra") == "palabras":
        palabras = ["LOVE BOMBING", "TRIANGULACIÓN", "GASLIGHTING", "ABUSO REACTIVO"]
        base = LEAD + ACT_CARD
        for k, p in enumerate(palabras):
            tk = base + k * 1.1
            if rel > tk:
                a = int(255 * min(1, (rel - tk) / 0.25))
                texto_centrado(d, 260 + k * 150, [p], F_PAL, (255, 92, 92) if k % 2 else (255, 214, 10), 8, a)

    if sc.get("final_t") and t > sc["final_t"]:
        a = int(255 * min(1, (t - sc["final_t"]) / 0.8))
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(a * 0.45)))
        texto_centrado(d, 720, sc["final"].split("\n"), F_FINAL, (255, 255, 255), 7, a, 1.35)

    for ln in sc["lineas"]:
        if ln["t0"] - 0.05 <= t <= ln["t1"] + 0.15:
            subtitulo_karaoke(d, ln, t)
    return capa


def gradar(im, sc, rel, dur):
    if sc.get("oscuro"):
        im = ImageEnhance.Brightness(im).enhance(1 - sc["oscuro"])
    if sc.get("frio"):
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: v * 0.88), g, b.point(lambda v: min(255, v * 1.1))))
    if sc.get("rojo"):
        pulso = 0.5 + 0.5 * math.sin(rel * 5)
        rojo = Image.new("RGB", im.size, (170, 0, 0))
        im = Image.blend(im, rojo, 0.10 + 0.12 * pulso)
        if rel < 0.35 or 1.0 < rel < 1.15:
            im = ImageEnhance.Brightness(im).enhance(1.9)
    return im


CLIPS = {}


def leer_clip(path):
    """Lee un clip animado (p. ej. de Wan 2.2) como lista de fotogramas PIL a 30 fps."""
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(info[0]), int(info[1])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    return [Image.frombuffer("RGB", (w, h), raw[i * w * h * 3:(i + 1) * w * h * 3]) for i in range(n)]


def base_animada(base, sc, t, img_dir):
    clip = sc.get("video") and os.path.join(img_dir, sc["video"])
    if not clip or clip not in CLIPS:
        return base
    fr = CLIPS[clip]
    i = int((t - sc["inicio"]) * FPS)
    n = len(fr)
    i = i % (2 * n - 2) if n > 1 else 0
    i = i if i < n else 2 * n - 2 - i  # ida y vuelta para cubrir toda la escena
    im = fr[i]
    esc = max(W / im.width, H / im.height)
    return im.resize((int(im.width * esc * 1.7), int(im.height * esc * 1.7)), Image.BILINEAR)


def frame_escena(base, sc, t):
    rel = t - sc["inicio"]
    dur = sc["dur"]
    p = suave(min(1, max(0, rel / dur)))
    z0, z1 = sc.get("zoom", [1.0, 1.1])
    z = z0 + (z1 - z0) * p
    fx, fy = sc.get("foco", [0.5, 0.5])
    dx = dy = 0
    caras = CARAS.get(sc["imagen"], {})
    mejor, wmax = None, 0.0
    for ln in sc["lineas"]:
        w = min(1.0, max(0.0, (t - ln["t0"] + 0.35) / 0.45), max(0.0, (ln["t1"] + 0.45 - t) / 0.45))
        if w > wmax:
            mejor, wmax = ln, w
    if mejor is not None:
        w = suave(wmax)
        c = caras.get(mejor["quien"])
        if c:
            fx = fx + (c[0] - fx) * 0.85 * w
            fy = fy + (c[1] + 0.06 - fy) * 0.85 * w
            z *= 1 + 0.22 * w
        if mejor["t0"] <= t <= mejor["t1"]:
            k = min(len(mejor["env"]) - 1, int((t - mejor["t0"]) * FPS))
            e = float(mejor["env"][k])
            z *= 1 + 0.018 * e
            dy -= 10 * e
    amp = sc.get("sacudir", 0)
    if amp:
        activo = any(ln["t0"] <= t <= ln["t1"] for ln in sc["lineas"][:1]) or sc.get("rojo")
        if activo:
            rnd = random.Random(int(t * FPS))
            dx, dy = rnd.uniform(-1, 1) * 18 * amp, rnd.uniform(-1, 1) * 18 * amp
    if sc.get("tantan_t") and t >= sc["tantan_t"]:
        k = min(3, int((t - sc["tantan_t"]) / 0.6) + 1)
        z *= 1 + 0.18 * k
        fy = fy - 0.02 * k
    im = encuadre(base, z, fx, fy, dx, dy)
    im = gradar(im, sc, rel, dur)
    if sc.get("tantan_t") and t >= sc["tantan_t"]:
        dt = (t - sc["tantan_t"]) % 0.6
        if dt < 0.08:
            im = ImageEnhance.Brightness(im).enhance(1.6)
        im = ImageEnhance.Color(im).enhance(0.6)
    return im


def main():
    cfg_path, img_dir, audio_dir, out = sys.argv[1:5]
    cfg = json.load(open(cfg_path))
    CARAS.update(cfg.get("caras", {}))
    escenas, total = construir_timeline(cfg, audio_dir)
    print(f"Duración total: {total:.1f} s, {len(escenas)} escenas")

    audio = mezclar_audio(escenas, total, cfg)
    wav_path = out + ".wav"
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(audio.tobytes())

    bases = {}
    for sc in escenas:
        if sc["imagen"] not in bases:
            bases[sc["imagen"]] = cargar_base(os.path.join(img_dir, sc["imagen"]))
        clip = sc.get("video") and os.path.join(img_dir, sc["video"])
        if clip and os.path.exists(clip) and clip not in CLIPS:
            CLIPS[clip] = leer_clip(clip)
            print("  clip animado:", sc["video"], len(CLIPS[clip]), "fotogramas")

    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", wav_path, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart", out,
    ], stdin=subprocess.PIPE)

    nframes = int(total * FPS)
    for f in range(nframes):
        t = f / FPS
        idx = max(i for i, sc in enumerate(escenas) if sc["inicio"] <= t)
        sc = escenas[idx]
        im = frame_escena(base_animada(bases[sc["imagen"]], sc, t, img_dir), sc, t)
        capa = capa_texto(t, sc, sc["inicio"])
        # fundido cruzado con la escena anterior
        rel = t - sc["inicio"]
        if idx > 0 and rel < XFADE:
            prev = escenas[idx - 1]
            im_prev = frame_escena(base_animada(bases[prev["imagen"]], prev, t, img_dir), prev, t)
            im = Image.blend(im_prev, im, rel / XFADE)
        if t > total - 1.0:
            im = ImageEnhance.Brightness(im).enhance(max(0, (total - t) / 1.0))
        im = im.convert("RGBA")
        im.alpha_composite(capa)
        ff.stdin.write(im.convert("RGB").tobytes())
        if f % 300 == 0:
            print(f"  {t:5.1f}s / {total:.1f}s", flush=True)
    ff.stdin.close()
    ff.wait()
    os.remove(wav_path)
    print("Listo:", out)


if __name__ == "__main__":
    main()
