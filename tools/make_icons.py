"""Genera los iconos de Rebaba Zero (boton 24/48 px claro/oscuro + icono PCM 64 px)."""
import sys
from PIL import Image, ImageDraw

OUT = sys.argv[1]
S = 16  # sobremuestreo


def draw(size, dark, with_bg=False):
    k = size / 24.0 * S
    W = int(size * S)
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def R(v):
        return int(round(v * k))

    if with_bg:
        d.rounded_rectangle([0, 0, W - 1, W - 1], radius=R(5), fill=(0, 16, 35, 255))

    if dark or with_bg:
        pad_fill, pad_edge, track, ghost = (122, 46, 46, 255), (255, 107, 107, 255), (255, 107, 107, 255), (150, 160, 175, 255)
    else:
        pad_fill, pad_edge, track, ghost = (244, 170, 170, 255), (198, 40, 40, 255), (198, 40, 40, 255), (140, 140, 140, 255)

    # pad vertical (x 6..13, y 3..21)
    px0, px1, py0, py1 = 6.5, 13.5, 3, 21
    d.rounded_rectangle([R(px0), R(py0), R(px1), R(py1)], radius=R(1.2), fill=pad_fill,
                        outline=pad_edge, width=max(1, R(1.0)))

    # rebaba eliminada: semicirculo punteado a la izquierda del pad
    cy, rr = 12, 3.6
    ghost_cx = px0 + 0.2
    for a0 in range(95, 265, 34):
        d.arc([R(ghost_cx - rr), R(cy - rr), R(ghost_cx + rr), R(cy + rr)],
              start=a0, end=a0 + 18, fill=ghost, width=max(1, R(1.1)))

    # pista que entra por la derecha; su punta redonda termina justo en el borde izquierdo del pad
    cx = px0 + rr
    d.rectangle([R(cx), R(cy - rr), R(24), R(cy + rr)], fill=track)
    d.ellipse([R(cx - rr), R(cy - rr), R(cx + rr), R(cy + rr)], fill=track)

    return im.resize((size, size), Image.LANCZOS)


for size in (24, 48):
    draw(size, dark=False).save(f"{OUT}/icon-light-{size}.png")
    draw(size, dark=True).save(f"{OUT}/icon-dark-{size}.png")
draw(64, dark=True, with_bg=True).save(f"{OUT}/icon-pcm-64.png")
print("ok")
