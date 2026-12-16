#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convierte la lámina de poses de la avatar de Santa Lucía en la tira de
fotogramas que usa js/lucia.js.

    py tools/sprite_lucia.py tools/lucia-dibujo.webp
    py tools/sprite_lucia.py tools/lucia-dibujo.webp --rejilla 4x3 --lado 192

La lámina es la del generador de imágenes: fondo transparente o magenta y
las poses en rejilla (por defecto 4 columnas × 3 filas). Escribe lucia-sprite.webp en la
raíz: una tira de LADO·n × LADO px, en el mismo orden en que se lee la lámina,
más la pose de parpadeo (tools/lucia-parpadeo.webp) al final si existe.
js/lucia.js decide qué número de pose corresponde a cada estado.

Se ejecuta una vez, a mano, cuando cambia el dibujo. Solo necesita Pillow.
  1. si la lámina no trae transparencia, quita el magenta también en mezclas (bordes y huecos del encaje), de modo
     que no queden halos rosas sobre fondo claro ni oscuro;
  2. corta cada celda de la rejilla y busca la figura dentro;
  3. reduce todas con la misma escala, apoyadas abajo y centradas por su
     centro de masas para que no «bailen» al cambiar de pose.
"""

import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "lucia-sprite.webp"
# Pose extra «ojos cerrados» de la pose 4 (quieta), retocada a mano: misma
# celda de la lámina con los ojos cerrados. Si existe, va al final de la tira.
PARPADEO = RAIZ / "tools" / "lucia-parpadeo.webp"

FONDO = (249, 4, 249)  # magenta del generador
UMBRAL = 40            # «magentidad» por debajo de la cual el píxel es figura
RANGO = 170            # de UMBRAL a UMBRAL+RANGO pasa de opaco a transparente
MARGEN = 4             # px de la lámina alrededor de la figura más grande
CALIDAD = 88


def pixeles(im):
    """Lista plana de píxeles (getdata está en desuso en Pillow 12+)."""
    f = getattr(im, "get_flattened_data", None)
    return list(f() if f else im.getdata())


def quitar_fondo(im):
    """Devuelve la lámina RGBA sin magenta, con el color desmezclado."""
    w, h = im.size
    datos = pixeles(im.convert("RGB"))
    fr, fg, fb = FONDO
    salida = []
    for r, g, b in datos:
        m = min(r, b) - g
        a = 1.0 - (m - UMBRAL) / RANGO
        if a >= 1.0:
            salida.append((r, g, b, 255))
            continue
        if a < 0.06:
            salida.append((0, 0, 0, 0))
            continue
        # el píxel es mezcla de figura y magenta: se quita la parte de magenta
        k = 1.0 - a
        salida.append((
            max(0, min(255, int((r - k * fr) / a))),
            max(0, min(255, int((g - k * fg) / a))),
            max(0, min(255, int((b - k * fb) / a))),
            int(a * 255),
        ))
    out = Image.new("RGBA", (w, h))
    out.putdata(salida)
    return out


def centro_x(celda):
    """Centro de masas horizontal del alfa."""
    alfa = celda.getchannel("A")
    w, h = celda.size
    columnas = [0] * w
    for i, v in enumerate(pixeles(alfa)):
        columnas[i % w] += v
    total = sum(columnas) or 1
    return sum(x * c for x, c in enumerate(columnas)) / total


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    args = sys.argv[1:]
    cols, filas, lado = 4, 3, 192
    if "--rejilla" in args:
        i = args.index("--rejilla")
        cols, filas = (int(x) for x in args[i + 1].lower().split("x"))
        del args[i:i + 2]
    if "--lado" in args:
        i = args.index("--lado")
        lado = int(args[i + 1])
        del args[i:i + 2]
    if not args:
        sys.exit(__doc__)

    im = Image.open(args[0])
    w, h = im.size
    print("lámina: {}×{} · rejilla {}×{}".format(w, h, cols, filas))
    im = im.convert("RGBA")
    borde = [im.getpixel((x, y)) for x in range(0, w, 8) for y in (0, h - 1)] + \
            [im.getpixel((x, y)) for y in range(0, h, 8) for x in (0, w - 1)]
    if sum(1 for p in borde if p[3] < 128) > len(borde) // 2:
        print("fondo: transparencia de la imagen")
        corte = 60   # el recorte deja motas semitransparentes cerca de las figuras
        # fuera las motas casi invisibles que deja el recorte
        limpia = im.copy()
        limpia.putalpha(im.getchannel("A").point(lambda v: 0 if v < 12 else v))
    else:
        print("fondo: magenta (se quita y se desmezcla)")
        corte = 30
        limpia = quitar_fondo(im)

    celdas = [limpia.crop((fx * w // cols, fy * h // filas, (fx + 1) * w // cols, (fy + 1) * h // filas))
              for fy in range(filas) for fx in range(cols)]
    if PARPADEO.exists():
        extra = Image.open(PARPADEO).convert("RGBA")
        extra.putalpha(extra.getchannel("A").point(lambda v: 0 if v < 12 else v))
        celdas.append(extra)
        print("parpadeo: {} (pose {})".format(PARPADEO.name, len(celdas) - 1))

    piezas = []
    for celda in celdas:
        bbox = celda.getchannel("A").point(lambda v: 255 if v > corte else 0).getbbox()
        if not bbox:
            sys.exit("La celda {} está vacía: revisa la rejilla.".format(len(piezas) + 1))
        pieza = celda.crop(bbox)
        piezas.append((pieza, centro_x(pieza)))

    # mismo lienzo cuadrado y misma escala para todas las poses
    lienzo_lado = max(max(p.width, p.height) for p, _ in piezas) + 2 * MARGEN
    tira = Image.new("RGBA", (lado * len(piezas), lado), (0, 0, 0, 0))
    for k, (pieza, cx) in enumerate(piezas):
        lienzo = Image.new("RGBA", (lienzo_lado, lienzo_lado), (0, 0, 0, 0))
        lienzo.alpha_composite(pieza, (int(round(lienzo_lado / 2 - cx)), lienzo_lado - MARGEN - pieza.height))
        tira.paste(lienzo.resize((lado, lado), Image.LANCZOS), (k * lado, 0))

    tira.save(SALIDA, quality=CALIDAD, method=6)
    print("escrito {} · {} poses · {}×{} · {:.0f} KB".format(
        SALIDA.name, len(piezas), tira.width, tira.height, SALIDA.stat().st_size / 1024))


if __name__ == "__main__":
    main()
