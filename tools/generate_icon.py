"""
One-off asset generation script: draws the "Channel Comb Tower" app icon
(a radio mast with a rising bar-chart "channel comb" representing discrete
NR-ARFCN/EARFCN/GSCN channel numbering) and writes it as a multi-resolution
Windows .ico plus a standalone .png for Linux desktop entries.

Run manually if the icon design needs to change:
    python tools/generate_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "app" / "assets"

CANVAS = 256
MARGIN = 18
BASELINE_Y = CANVAS - 46

# Palette: dark slate mast, LTE blue for the shorter/inner bars, NR violet
# for the taller/outer bars - a two-tone hint at dual-technology support
# without needing any text.
COLOR_MAST = (30, 41, 59, 255)        # slate-800
COLOR_LTE = (37, 99, 235, 255)        # blue-600
COLOR_NR = (124, 58, 237, 255)        # violet-600
COLOR_BASELINE = (100, 116, 139, 255)  # slate-500


def _draw_icon(size: int) -> Image.Image:
    # Draw at a fixed high-resolution canvas and resize down, so stroke
    # widths/proportions stay consistent across every output size.
    img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Radio mast: a simple triangular silhouette, legible even when
    # downscaled to 16x16.
    apex = (70, 40)
    base_left = (40, BASELINE_Y)
    base_right = (100, BASELINE_Y)
    draw.polygon([apex, base_left, base_right], fill=COLOR_MAST)

    # Channel comb: four vertical bars of increasing height, representing
    # discrete frequency-raster channel numbers (ARFCN/EARFCN/GSCN).
    bar_width = 24
    bar_gap = 10
    bar_heights = (40, 62, 84, 106)
    bar_colors = (COLOR_LTE, COLOR_LTE, COLOR_NR, COLOR_NR)
    x = 118
    for height, color in zip(bar_heights, bar_colors):
        top = BASELINE_Y - height
        draw.rounded_rectangle([x, top, x + bar_width, BASELINE_Y], radius=6, fill=color)
        x += bar_width + bar_gap

    # Baseline shared by the mast and the comb.
    draw.line([(MARGIN, BASELINE_Y), (CANVAS - MARGIN, BASELINE_Y)], fill=COLOR_BASELINE, width=4)

    return img.resize((size, size), Image.LANCZOS) if size != CANVAS else img


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    master = _draw_icon(CANVAS)
    png_path = OUT_DIR / "icon.png"
    master.save(png_path)

    ico_path = OUT_DIR / "icon.ico"
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_path, format="ICO", sizes=ico_sizes)

    print(f"Wrote {png_path}")
    print(f"Wrote {ico_path} ({len(ico_sizes)} sizes)")


if __name__ == "__main__":
    main()
