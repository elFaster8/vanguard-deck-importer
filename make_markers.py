"""Draws the power and critical marker pictures in assets/.

Run by hand after changing them:  python3 make_markers.py
"""
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 480, 240
ASSETS = Path(__file__).with_name('assets')
DARK = (9, 13, 24)


def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf', size)


def marker(name, fill, words, size, star=False):
    image = Image.new('RGB', (WIDTH, HEIGHT), fill)
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, WIDTH - 11, HEIGHT - 11), outline=(255, 255, 255), width=10)
    centre = WIDTH / 2
    if star:
        cx, cy = 150, HEIGHT / 2 + 4
        points = [(cx + (84 if i % 2 == 0 else 36) * sin(i * pi / 5),
                   cy - (84 if i % 2 == 0 else 36) * cos(i * pi / 5)) for i in range(10)]
        draw.polygon(points, fill=(255, 221, 64), outline=DARK, width=6)
        centre = 340
    draw.text((centre, HEIGHT / 2), words, font=font(size), fill=(255, 255, 255), anchor='mm',
              stroke_width=7, stroke_fill=DARK)
    image.save(ASSETS / f'marker_{name}.png')


marker('5000', (38, 98, 190), '+5000', 112)
marker('10000', (38, 134, 82), '+10000', 94)
marker('crit', (176, 44, 44), '+1', 130, star=True)
marker('100m', (112, 52, 168), '+100M', 112)
