"""Draws the power and critical marker pictures in assets/.

Run by hand after changing them:  python3 make_markers.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 480, 240
ASSETS = Path(__file__).with_name('assets')
DARK = (9, 13, 24)
# The game's own critical trigger symbol, on a white background.
CRITICAL_ICON = 'critical_icon.png'


def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf', size)


def critical_icon(height):
    """The symbol with its white background taken out."""
    icon = Image.open(ASSETS / CRITICAL_ICON).convert('RGB')
    pixels = []
    for red, green, blue in icon.getdata():
        # The symbol is yellow (little blue), the background white (all blue).
        cover = min(1.0, (255 - blue) / 140)
        if cover <= 0.04:
            pixels.append((255, 221, 64, 0))
            continue
        pixels.append(tuple(max(0, min(255, round(255 - (255 - v) / cover)))
                            for v in (red, green, blue)) + (round(cover * 255),))
    cut = Image.new('RGBA', icon.size)
    cut.putdata(pixels)
    cut = cut.crop(cut.getchannel('A').getbbox())
    return cut.resize((round(cut.width * height / cut.height), height), Image.LANCZOS)


def marker(name, fill, words, size, icon=False):
    image = Image.new('RGB', (WIDTH, HEIGHT), fill)
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, WIDTH - 11, HEIGHT - 11), outline=(255, 255, 255), width=10)
    centre = WIDTH / 2
    if icon:
        symbol = critical_icon(196)
        place = (140 - symbol.width // 2, (HEIGHT - symbol.height) // 2)
        # A thin dark edge so the yellow stands out on the red.
        edge = symbol.getchannel('A').filter(ImageFilter.MaxFilter(9))
        image.paste(DARK, place, edge)
        image.paste(symbol, place, symbol)
        centre = 340
    draw.text((centre, HEIGHT / 2), words, font=font(size), fill=(255, 255, 255), anchor='mm',
              stroke_width=7, stroke_fill=DARK)
    image.save(ASSETS / f'marker_{name}.png')


marker('1000', (88, 100, 122), '+1000', 112)
marker('2000', (184, 108, 24), '+2000', 112)
marker('5000', (38, 98, 190), '+5000', 112)
marker('10000', (38, 134, 82), '+10000', 94)
marker('crit', (176, 44, 44), '+1', 130, icon=True)
marker('100m', (112, 52, 168), '+100M', 112)
