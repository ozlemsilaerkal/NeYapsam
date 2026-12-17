"""NeYapsam uygulama ikonlarını üretir: denizin üstünde batan retro çizgili güneş.

Kullanım (Pillow gerekir: pip install pillow):
    python tools/make_icons.py                    # mobile/assets/images içine yazar
    python tools/make_icons.py --preview out.png  # sadece önizleme

Tasarım 0..1 arası "birim" koordinatlarda tanımlı; her dosya aynı tasarımdan üretilir.
Kenarların pürüzsüz olması için 3 kat büyük çizip sonra küçültüyoruz (supersampling).
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

# ---------- Renkler (gün batımı paleti) ----------
SKY_TOP = (255, 78, 106)      # #FF4E6A  mercan
SKY_BOTTOM = (255, 179, 71)   # #FFB347  amber (ufka yakın)
SUN = (255, 224, 102)         # #FFE066  güneş sarısı
SEA = (74, 31, 92)            # #4A1F5C  akşam moru
REFLECTION = (255, 179, 71)   # #FFB347  denizdeki güneş yansıması

# ---------- Geometri (birim koordinatlar, 1024'lük ikon tuvali) ----------
HORIZON = 0.66
SUN_R = 0.27
# Güneşteki yatay boşluklar: (üst kenar, kalınlık) - ufka yaklaştıkça kalınlaşır
SUN_GAPS = ((0.50, 0.012), (0.555, 0.018), (0.605, 0.024))
# Denizdeki yansıma çizgileri: (genişlik, üst kenar)
REFLECTIONS = ((0.36, 0.72), (0.24, 0.79), (0.13, 0.86))
REFLECTION_H = 0.022

SS = 3  # supersampling katsayısı
SIZE = 1024
# Android uyarlanabilir ikonda 108 birimlik tuvalin ortadaki 72'si görünür
ADAPTIVE_SCALE = 72 / 108


class Canvas:
    """Birim koordinatları piksele çevirir; scale < 1 ise tasarımı ortaya doğru küçültür."""

    def __init__(self, size: int, scale: float = 1.0, background=(0, 0, 0, 0)):
        self.n = size * SS
        self.size = size
        self.scale = scale
        self.img = Image.new("RGBA", (self.n, self.n), background)
        self.draw = ImageDraw.Draw(self.img)

    def x(self, v: float) -> float:
        return (0.5 + (v - 0.5) * self.scale) * self.n

    y = x  # kare tuval: aynı dönüşüm

    def length(self, v: float) -> float:
        return v * self.scale * self.n

    def result(self) -> Image.Image:
        return self.img.resize((self.size, self.size), Image.LANCZOS)


def _mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


def draw_sky_and_sea(c: Canvas) -> None:
    """Satır satır: ufkun üstü mercandan ambere geçiş, altı düz mor deniz.
    Tuvalin tamamını doldurur (uyarlanabilir ikonda görünür alanın dışı da dolu olmalı)."""
    horizon_px = c.y(HORIZON)
    for row in range(c.n):
        if row >= horizon_px:
            color = SEA + (255,)
        else:
            design_y = 0.5 + (row / c.n - 0.5) / c.scale  # pikselin tasarımdaki karşılığı
            t = min(max(design_y / HORIZON, 0.0), 1.0)
            color = _mix(SKY_TOP, SKY_BOTTOM, t)
        c.draw.line((0, row, c.n, row), fill=color)


def draw_sun_and_reflection(c: Canvas, sun_color=SUN + (255,), reflection_color=REFLECTION + (255,)) -> None:
    # Güneş: ufkun üstünde kalan yarım daire, içinden yatay boşluklar kesilmiş
    mask = Image.new("L", (c.n, c.n), 0)
    md = ImageDraw.Draw(mask)
    cx, cy, r = c.x(0.5), c.y(HORIZON), c.length(SUN_R)
    md.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    md.rectangle((0, cy, c.n, c.n), fill=0)
    for top, h in SUN_GAPS:
        md.rectangle((0, c.y(top), c.n, c.y(top + h)), fill=0)
    c.img.paste(Image.new("RGBA", (c.n, c.n), sun_color), (0, 0), mask)

    # Yansıma: ortalanmış, gittikçe kısalan yuvarlak uçlu çizgiler
    for width, top in REFLECTIONS:
        c.draw.rounded_rectangle(
            (c.x(0.5 - width / 2), c.y(top), c.x(0.5 + width / 2), c.y(top + REFLECTION_H)),
            radius=c.length(REFLECTION_H / 2),
            fill=reflection_color,
        )


def full_icon(size: int) -> Image.Image:
    c = Canvas(size)
    draw_sky_and_sea(c)
    draw_sun_and_reflection(c)
    return c.result()


def rounded(img: Image.Image, radius_ratio: float = 0.23) -> Image.Image:
    """Köşeleri yuvarlatılmış kopya (açılış ekranı ve önizleme için)."""
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, img.width - 1, img.height - 1), radius=int(img.width * radius_ratio), fill=255
    )
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def build_all(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Ana ikon: kare, kenardan kenara (köşeleri telefon kendisi yuvarlar)
    full_icon(SIZE).save(out_dir / "icon.png")

    # Android uyarlanabilir ikon: arka plan (gökyüzü + deniz) ve ön plan (güneş + yansıma)
    # aynı ölçekle çizilir ki ufuk çizgisi iki katmanda da aynı yerde olsun
    bg = Canvas(SIZE, ADAPTIVE_SCALE)
    draw_sky_and_sea(bg)
    bg.result().save(out_dir / "android-icon-background.png")

    fg = Canvas(SIZE, ADAPTIVE_SCALE)
    draw_sun_and_reflection(fg)
    fg.result().save(out_dir / "android-icon-foreground.png")

    # Tek renk (Android 13+ tema ikonları): şekil beyaz, rengi sistem verir
    mono = Canvas(SIZE, ADAPTIVE_SCALE)
    draw_sun_and_reflection(mono, (255, 255, 255, 255), (255, 255, 255, 255))
    mono.result().save(out_dir / "android-icon-monochrome.png")

    # Açılış ekranı: krem zemin (app.json) üzerinde yuvarlak köşeli ikon
    rounded(full_icon(SIZE)).save(out_dir / "splash-icon.png")

    full_icon(48).save(out_dir / "favicon.png")


def build_preview(path: Path) -> None:
    sizes, pad = (256, 96, 48), 24
    sheet = Image.new("RGBA", (pad + sum(s + pad for s in sizes), 256 + 2 * pad), (240, 240, 240, 255))
    x = pad
    for s in sizes:
        sheet.alpha_composite(rounded(full_icon(s)), (x, pad))
        x += s + pad
    sheet.save(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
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
        build_all(args.out)
        print(f"İkonlar yazıldı: {args.out}")
