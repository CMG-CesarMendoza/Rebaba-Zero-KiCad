"""Genera el logo y el banner de Rebaba Zero.

Uso:  python tools/make_brand.py
Deja  assets/logo.svg, assets/logo.png (512 px), assets/banner.png (1280x400)
"""
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "assets")

BG_TOP = (16, 28, 48)
BG_BOT = (5, 11, 22)
GRID = (30, 45, 70)
PAD = (150, 44, 40)
PAD_EDGE = (255, 120, 104)
TRACK = (255, 107, 94)
GHOST = (125, 139, 166)
WHITE = (240, 244, 250)
MUTED = (150, 162, 184)

# Geometria del simbolo en una caja de 512 (mismas cuentas para SVG y PNG)
PAD_X0, PAD_X1, PAD_Y0, PAD_Y1, PAD_R = 168, 268, 120, 392, 18
R = 52                          # radio de la pista
CY = 256
CAP_CX = PAD_X0 + R             # la punta toca justo el borde izquierdo del pad
GHOST_CX = PAD_X0 + 4           # donde estaba la punta antes (asomaba)


def font(name, size):
    for path in (f"/usr/share/fonts/opentype/inter/{name}.otf",
                 f"/usr/share/fonts/truetype/inter/{name}.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.truetype("DejaVuSans-Bold.ttf", size)


def gradient(w, h, top, bot):
    im = Image.new("RGB", (w, h), top)
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return im


def draw_mark(size, rounded=True, top=BG_TOP, bot=BG_BOT, border=None):
    """Simbolo cuadrado (con sobremuestreo para bordes suaves)."""
    S = 4
    W = size * S
    k = W / 512.0

    def s(v):
        return int(round(v * k))

    bg = gradient(W, W, top, bot).convert("RGBA")
    d = ImageDraw.Draw(bg)
    # rejilla de puntos tipo PCB
    for gx in range(32, 512, 32):
        for gy in range(32, 512, 32):
            d.ellipse([s(gx) - s(1.6), s(gy) - s(1.6), s(gx) + s(1.6), s(gy) + s(1.6)], fill=GRID)
    # pad
    d.rounded_rectangle([s(PAD_X0), s(PAD_Y0), s(PAD_X1), s(PAD_Y1)], radius=s(PAD_R),
                        fill=PAD, outline=PAD_EDGE, width=s(7))
    # rebaba eliminada: arco punteado a la izquierda del pad
    for a0 in range(96, 264, 21):
        d.arc([s(GHOST_CX - R), s(CY - R), s(GHOST_CX + R), s(CY + R)], start=a0, end=a0 + 11,
              fill=GHOST, width=s(7))
    # pista con punta redonda que termina exacto en el borde del pad
    d.rectangle([s(CAP_CX), s(CY - R), W, s(CY + R)], fill=TRACK)
    d.ellipse([s(CAP_CX - R), s(CY - R), s(CAP_CX + R), s(CY + R)], fill=TRACK)

    if rounded:
        mask = Image.new("L", (W, W), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, W - 1], radius=s(112), fill=255)
        out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        out.paste(bg, (0, 0), mask)
        bg = out
        if border:
            ImageDraw.Draw(bg).rounded_rectangle([s(3), s(3), W - 1 - s(3), W - 1 - s(3)], radius=s(110),
                                                 outline=border, width=s(5))
    return bg.resize((size, size), Image.LANCZOS)


def svg_mark():
    hexc = lambda c: "#%02x%02x%02x" % c  # noqa: E731
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="1.6"/>' for x in range(32, 512, 32) for y in range(32, 512, 32))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <title>Rebaba Zero</title>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{hexc(BG_TOP)}"/><stop offset="1" stop-color="{hexc(BG_BOT)}"/>
    </linearGradient>
    <clipPath id="clip"><rect width="512" height="512" rx="112"/></clipPath>
  </defs>
  <g clip-path="url(#clip)">
    <rect width="512" height="512" fill="url(#bg)"/>
    <g fill="{hexc(GRID)}">{dots}</g>
    <rect x="{PAD_X0}" y="{PAD_Y0}" width="{PAD_X1 - PAD_X0}" height="{PAD_Y1 - PAD_Y0}" rx="{PAD_R}"
          fill="{hexc(PAD)}" stroke="{hexc(PAD_EDGE)}" stroke-width="7"/>
    <path d="M {GHOST_CX} {CY - R} A {R} {R} 0 0 0 {GHOST_CX} {CY + R}" fill="none"
          stroke="{hexc(GHOST)}" stroke-width="7" stroke-dasharray="17 13" stroke-linecap="round"/>
    <path d="M 512 {CY - R} L {CAP_CX} {CY - R} A {R} {R} 0 0 0 {CAP_CX} {CY + R} L 512 {CY + R} Z"
          fill="{hexc(TRACK)}"/>
  </g>
</svg>
'''


def banner():
    W, H, S = 1280, 400, 2
    im = gradient(W * S, H * S, BG_TOP, BG_BOT).convert("RGBA")
    d = ImageDraw.Draw(im)
    for gx in range(20, W, 40):
        for gy in range(20, H, 40):
            d.ellipse([(gx - 1.4) * S, (gy - 1.4) * S, (gx + 1.4) * S, (gy + 1.4) * S], fill=GRID)
    mark = draw_mark(260 * S, top=(28, 46, 76), bot=(12, 22, 40), border=(58, 78, 112))
    im.alpha_composite(mark, (70 * S, 70 * S))

    title = font("InterDisplay-ExtraBold", 92 * S)
    sub = font("Inter-Medium", 27 * S)
    tag = font("Inter-SemiBold", 20 * S)
    x = 380 * S
    d.text((x, 92 * S), "Rebaba", font=title, fill=WHITE)
    w_reb = d.textlength("Rebaba ", font=title)
    d.text((x + w_reb, 92 * S), "Zero", font=title, fill=TRACK)
    d.text((x + 4 * S, 212 * S), "Un botón para KiCad 10: la punta de cada pista", font=sub, fill=MUTED)
    d.text((x + 4 * S, 250 * S), "queda dentro del pad, sin importar el ancho.", font=sub, fill=MUTED)
    # etiquetas
    tx = x + 4 * S
    for label in ("KiCad 10", "API IPC", "Python", "MIT"):
        tw = d.textlength(label, font=tag)
        d.rounded_rectangle([tx, 306 * S, tx + tw + 28 * S, 342 * S], radius=18 * S,
                            outline=(70, 88, 120), width=2 * S)
        d.text((tx + 14 * S, 312 * S), label, font=tag, fill=WHITE)
        tx += tw + 44 * S
    return im.resize((W, H), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "logo.svg"), "w", encoding="utf-8") as f:
        f.write(svg_mark())
    svg_path = os.path.join(OUT, "logo.svg")
    png_path = os.path.join(OUT, "logo.png")
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", "512", "-h", "512", svg_path, "-o", png_path], check=True)
    else:
        draw_mark(512).save(png_path)
    banner().convert("RGB").save(os.path.join(OUT, "banner.png"), optimize=True)
    print("ok")


if __name__ == "__main__":
    main()
