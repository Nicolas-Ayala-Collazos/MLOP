"""Render the explanatory GIF from the local MLOP movement simulation.

Run from the repo root with Pillow installed:
  python scripts/render_relevo_gif.py
"""
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NODES = {"inicio": (78, 161), "cruce": (239, 161), "directo": (401, 161),
         "desvio": (401, 226), "meta": (571, 161)}
BG, PANEL, WHITE = "#111b31", "#1b2b47", "#f2f6ff"
GRAY, BLUE, GREEN, CORAL = "#a9b8d1", "#82bdff", "#62e6a8", "#ffae91"


def simular(escenario):
    return json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "examples/ros2/movimiento.py"), "--escenario", escenario],
        text=True, encoding="utf-8",
    ))


@lru_cache(None)
def fuente(tamano, bold=False):
    archivo = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(Path(os.environ.get("MLOP_FONT_DIR", "/usr/share/fonts/truetype/dejavu")) / archivo), tamano)


def dibujar(escenario, etapa, posicion, subtitulo, detalle, avance=()):
    img = Image.new("RGB", (650, 350), BG)
    d = ImageDraw.Draw(img)
    def txt(xy, frase, n, color=WHITE, bold=False, anchor=None):
        d.text(xy, frase, font=fuente(n, bold), fill=color, anchor=anchor)

    txt((25, 18), "MLOP  /  ROBÓTICA SIMULADA", 15, GREEN, True)
    txt((25, 42), "¿Quién mueve el robot si A pierde el enlace?", 24, WHITE, True)
    txt((25, 76), escenario, 16, GRAY)
    d.rounded_rectangle((20, 107, 630, 258), radius=17, fill=PANEL)
    perdido = etapa >= 1
    for a, b in (("inicio", "cruce"), ("cruce", "directo"), ("directo", "meta"),
                 ("cruce", "desvio"), ("desvio", "meta")):
        ruta = (a, b)
        if ruta in avance:
            color, ancho = (BLUE if b == "cruce" else GREEN), 5
        elif ruta == ("cruce", "directo") and perdido:
            color, ancho = CORAL, 3
        else:
            color, ancho = "#536781", 3
        d.line((NODES[a], NODES[b]), fill=color, width=ancho)
    for clave, label in (("inicio", "Inicio"), ("cruce", "Cruce"), ("directo", "Directo"),
                         ("desvio", "Desvío"), ("meta", "Meta")):
        x, y = NODES[clave]
        d.ellipse((x-7, y-7, x+7, y+7), fill=GRAY if clave != "meta" else GREEN)
        txt((x, y+29 if clave != "desvio" else y+19), label, 14, WHITE, False, "mm")
    if perdido:
        d.ellipse((309, 150, 331, 172), fill=PANEL)
        txt((320, 160), "×", 24, CORAL, True, "mm")

    x, y = posicion
    color = BLUE if not perdido else CORAL if etapa in (1, 5) else GREEN
    d.rounded_rectangle((x-20, y-14, x+20, y+14), radius=9, fill=color, outline=BG, width=3)
    d.ellipse((x-11, y-3, x-5, y+3), fill=BG)
    d.ellipse((x+5, y-3, x+11, y+3), fill=BG)
    txt((25, 271), subtitulo, 21, color, True)
    txt((25, 305), detalle, 15, WHITE)
    return img


def main():
    caso_a = simular("perdida_enlace")
    caso_b = simular("sin_pose")
    assert caso_a["ultima_confirmada"] == "meta" and caso_b["ultima_confirmada"] == "cruce"
    eventos = caso_a["eventos"]
    assert next(e["pose"] for e in eventos if e["accion"] == "pose_reconciliada") == "cruce"
    assert [e["pose_simulada"] for e in eventos if e["accion"] == "paso_simulado"] == ["cruce", "desvio", "meta"]
    assert any(e["accion"] == "detenido_sin_pose" for e in caso_b["eventos"])
    frames, tiempos = [], []
    avance = ()
    escenario = "1 de 2  ·  Relevo con posición confirmada"

    def cuadro(p, etapa, titulo, detalle, ms):
        frames.append(dibujar(escenario, etapa, p, titulo, detalle, avance))
        tiempos.append(ms)

    def mover(a, b, etapa, titulo, detalle):
        nonlocal avance
        avance += ((a, b),)
        x, y = NODES[a]
        xx, yy = NODES[b]
        for i in range(1, 10):
            cuadro((x+(xx-x)*i//9, y+(yy-y)*i//9), etapa, titulo, detalle, 90)

    cuadro(NODES["inicio"], 0, "A inicia la misión", "Agente A (Python) conduce al robot hacia el cruce.", 1050)
    mover("inicio", "cruce", 0, "A lleva el robot al cruce", "Meta original: llegar al mismo destino.")
    cuadro(NODES["cruce"], 1, "A pierde el enlace", "El robot espera. B todavía no da ninguna orden de movimiento.", 1200)
    cuadro(NODES["cruce"], 2, "B confirma: el robot está en el cruce", "El agente de respaldo puede seguir por el desvío.", 1400)
    mover("cruce", "desvio", 3, "B toma el relevo", "Cambia el camino, no la meta.")
    mover("desvio", "meta", 3, "B toma el relevo", "Cambia el camino, no la meta.")
    cuadro(NODES["meta"], 4, "Llegada confirmada", "El robot alcanza la meta original por la ruta alterna.", 1600)
    escenario = "2 de 2  ·  Relevo sin posición confirmada"
    avance = (("inicio", "cruce"),)
    cuadro(NODES["cruce"], 5, "Sin posición confirmada: no se mueve", "El robot queda en el cruce y no se declara llegada.", 2350)
    salida = ROOT / "docs/assets/relevo-robot-ros2.gif"
    salida.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(salida, save_all=True, append_images=frames[1:], duration=tiempos,
                   loop=0, optimize=True)
    with Image.open(salida) as gif:
        assert gif.n_frames == len(frames) and gif.size == (650, 350)
    print(f"{salida}: {len(frames)} fotogramas, {sum(tiempos)/1000:.1f} s")


if __name__ == "__main__":
    main()
