"""Turn Blender PNG renders into the captioned MLOP GIF.

python scripts/empaquetar_brazo_gif.py /tmp/mlop-arm docs/assets/relevo-brazo-blender.gif
Requires Pillow. Captions are composited after Blender renders the 3D scene.
"""
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

source = Path(sys.argv[1])
dest = Path(sys.argv[2])
files = sorted(source.glob("brazo-*.png"))
if [p.stem for p in files] != [f"brazo-{i:04}" for i in range(1, 72, 2)]:
    raise SystemExit("Se requieren los 36 fotogramas Blender, del 0001 al 0071, de dos en dos.")

font = ImageFont.truetype("DejaVuSans.ttf", 14)
small = ImageFont.truetype("DejaVuSans-Bold.ttf", 12)
large = ImageFont.truetype("DejaVuSans-Bold.ttf", 21)
frames, delays = [], []
for i, p in enumerate(files):
    n = i*2+1
    img = Image.new("RGB", (520, 380), "#111c30")
    with Image.open(p) as render:
        img.paste(render.convert("RGB"), (0, 32))
    if n <= 23:
        key, status, color = "01  /  AGENTE A", "Recoge y eleva la pieza", "#8fc6ff"
    elif n < 39:
        key, status, color = "02  /  ENLACE PERDIDO", "El brazo se queda en pausa", "#ffaf84"
    elif n < 61:
        key, status, color = "03  /  AGENTE B CONFIRMA LA POSE", "Retoma hacia la misma meta", "#86ecbf"
    else:
        key, status, color = "04  /  TAREA COMPLETADA", "La pieza llega a la estación verde", "#86ecbf"
    draw = ImageDraw.Draw(img)
    draw.text((16, 9), "MLOP   /   BRAZO ROBÓTICO", fill="#ecf4ff", font=small)
    draw.text((504, 9), "SIMULACIÓN 3D", anchor="ra", fill="#b7c5da", font=small)
    draw.text((16, 341), key, fill=color, font=small)
    draw.text((16, 354), status, fill="#ecf4ff", font=large)
    draw.text((504, 361), "Blender", anchor="ra", fill="#b7c5da", font=font)
    frames.append(img)
    delays.append(170 + (430 if i == 0 else 0) + (240 if n == 25 else 0) + (620 if i == len(files)-1 else 0))

# One palette for the sequence: less colour flicker and fewer changed pixels.
sheet = Image.new("RGB", (260*4, 190*2))
for k, i in enumerate((0, 5, 10, 13, 19, 24, 30, 35)):
    sheet.paste(frames[i].resize((260,190)), ((k%4)*260,(k//4)*190))
palette = sheet.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
dest.parent.mkdir(parents=True, exist_ok=True)
frames[0].save(dest, save_all=True, append_images=frames[1:], duration=delays, optimize=True, loop=0)
with Image.open(dest) as gif:
    assert gif.size == (520, 380) and gif.n_frames >= 24
    print(f"{gif.n_frames} fotogramas únicos; bucle de {sum(delays)/1000:.1f} s; {dest.stat().st_size} bytes")
