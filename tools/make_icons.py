"""NeYapsam uygulama ikonlarını üretir: konum iğnesi + içinde güneş.

Kullanım (Pillow gerekir: pip install pillow):
    python tools/make_icons.py                    # mobile/assets/images içine yazar
    python tools/make_icons.py --preview out.png  # sadece önizleme

Tüm çizim 0..1 arası "birim" koordinatlarda tanımlı; her boyut aynı tasarımdan üretilir.
Kenarların pürüzsüz olması için 4 kat büyük çizip sonra küçültüyoruz (supersampling).
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw

GREEN = (47, 111, 78, 255)    # #2F6F4E  Muğla çam yeşili (uygulamanın ana rengi)
CREAM = (247, 245, 240, 255)  # #F7F5F0  uygulamanın arka plan rengi
SUN = (242, 184, 75, 255)     # #F2B84B  sıcak güneş sarısı
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)

SUPERSAMPLE = 4

# Ölçekler: 1.0 = tasarım tuvali. Android uyarlanabilir ikonda tuvalin ~2/3'ü görünür,
# bu yüzden orada daha küçük çiziyoruz ama ekranda ana ikonla aynı büyüklükte görünür.
ICON_SCALE = 1.12
ADAPTIVE_SCALE = 0.75

# İğnenin birim koordinatlardaki geometrisi (tasarım tuvalinin ortasında)
HEAD_CENTER = (0.5, 0.42)
HEAD_R = 0.22
TIP = (0.5, 0.80)
WINDOW_R = 0.15  # iğnenin içindeki yuvarlak "pencere"
SUN_R = 0.068
RAY_INNER, RAY_OUTER, RAY_WIDTH = 0.098, 0.122, 0.034
RAY_COUNT = 6


def _pin_polygon(scale: float, size: int) -> tuple[list[tuple[float, float]], tuple[float, float], float]:
    """İğnenin sivri kısmı: uçtan başa teğet iki doğru. Baş dairesi ayrıca çizilir."""
    def p(x, y):  # birim koordinatı -> piksel (ortadan ölçekleyerek)
        return ((0.5 + (x - 0.5) * scale) * size, (0.5 + (y - 0.5) * scale) * size)

    cx, cy = HEAD_CENTER
    d = TIP[1] - cy
    beta = math.acos(HEAD_R / d)  # teğet noktalarının açısı
    down = math.pi / 2
    left = (cx + HEAD_R * math.cos(down + beta), cy + HEAD_R * math.sin(down + beta))
    right = (cx + HEAD_R * math.cos(down - beta), cy + HEAD_R * math.sin(down - beta))
    return [p(*left), p(*TIP), p(*right)], p(cx, cy), HEAD_R * scale * size


def draw_mark(
    size: int,
    scale: float,
    background,
    pin_color,
    window_color,
    sun_color,
    variant: str = "B",
) -> Image.Image:
    big = size * SUPERSAMPLE
    img = Image.new("RGBA", (big, big), background)
    draw = ImageDraw.Draw(img)

    polygon, (hx, hy), head_r = _pin_polygon(scale, big)
    draw.polygon(polygon, fill=pin_color)
    draw.ellipse((hx - head_r, hy - head_r, hx + head_r, hy + head_r), fill=pin_color)

    unit = scale * big  # 1 birimin piksel karşılığı
    if variant == "A":
        r = 0.105 * unit
        draw.ellipse((hx - r, hy - r, hx + r, hy + r), fill=sun_color)
    else:
        w = WINDOW_R * unit
        draw.ellipse((hx - w, hy - w, hx + w, hy + w), fill=window_color)
        s = SUN_R * unit
        draw.ellipse((hx - s, hy - s, hx + s, hy + s), fill=sun_color)
        for i in range(RAY_COUNT):
            angle = 2 * math.pi * i / RAY_COUNT
            x1, y1 = hx + RAY_INNER * unit * math.cos(angle), hy + RAY_INNER * unit * math.sin(angle)
            x2, y2 = hx + RAY_OUTER * unit * math.cos(angle), hy + RAY_OUTER * unit * math.sin(angle)
            width = RAY_WIDTH * unit
            draw.line((x1, y1, x2, y2), fill=sun_color, width=round(width))
            # yuvarlak uçlar
            for x, y in ((x1, y1), (x2, y2)):
                draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=sun_color)

    return img.resize((size, size), Image.LANCZOS)


def build_all(out_dir: Path, variant: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Ana ikon: tam dolu yeşil kare (köşeleri telefon kendisi yuvarlar)
    draw_mark(1024, ICON_SCALE, GREEN, CREAM, GREEN, SUN, variant).save(out_dir / "icon.png")

    # Android uyarlanabilir ikon: telefon kenarları keser; çizim ortadaki güvenli alanda kalmalı
    draw_mark(1024, ADAPTIVE_SCALE, CLEAR, CREAM, GREEN, SUN, variant).save(out_dir / "android-icon-foreground.png")
    Image.new("RGBA", (1024, 1024), GREEN).save(out_dir / "android-icon-background.png")
    # Tek renk (Android 13+ tema ikonları): şekil beyaz, pencere şeffaf; rengi sistem verir
    draw_mark(1024, ADAPTIVE_SCALE, CLEAR, WHITE, CLEAR, WHITE, variant).save(out_dir / "android-icon-monochrome.png")

    # Açılış ekranı: yeşil arka plan app.json'dan gelir, burada sadece işaret
    draw_mark(1024, 1.0, CLEAR, CREAM, GREEN, SUN, variant).save(out_dir / "splash-icon.png")

    draw_mark(48, ICON_SCALE, GREEN, CREAM, GREEN, SUN, variant).save(out_dir / "favicon.png")


def build_preview(path: Path) -> None:
    """İki varyantı büyük ve telefon ekranındaki gerçek boyutlarda yan yana gösterir."""
    sizes = [256, 96, 48]
    pad = 24
    width = pad + sum(s + pad for s in sizes)
    sheet = Image.new("RGBA", (width, 2 * (256 + pad) + pad), (230, 230, 230, 255))
    for row, variant in enumerate("AB"):
        x = pad
        for s in sizes:
            icon = draw_mark(s, ICON_SCALE, GREEN, CREAM, GREEN, SUN, variant)
            # telefondaki gibi yuvarlak maske
            mask = Image.new("L", (s, s), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, s - 1, s - 1), fill=255)
            sheet.paste(icon, (x, pad + row * (256 + pad)), mask)
            x += s + pad
    sheet.save(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=["A", "B"], default="B")
    parser.add_argument("--preview", type=Path)
    parser.add_argument(
        "--out", type=Path,
        default=Path(__file__).resolve().parent.parent / "mobile" / "assets" / "images",
    )
    args = parser.parse_args()
    if args.preview:
        build_preview(args.preview)
        print(f"Önizleme: {args.preview}")
    else:
        build_all(args.out, args.variant)
        print(f"İkonlar yazıldı: {args.out}")
