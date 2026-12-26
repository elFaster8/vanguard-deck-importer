"""Draws stand-in cards for markers that have no English card yet. Run once: python3 make_standins.py"""
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 960, 1399
VEIL_RULES = (
    'This circle has a Veil Zone. Cards there are Veil cards and are placed face up.',
    'When this marker is placed, choose up to 1 card from your hand or drop and put it into this '
    "circle's Veil Zone. If it came from your hand, draw 1.",
    "If this circle's Veil Zone has a Veil card and your vanguard is grade 3 or greater, the unit on "
    'this circle gets +5000 Power during battles in which it attacks. (Lost if the Veil card leaves '
    'during that battle.)',
)


def font(size, bold=False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def veil_marker():
    card = Image.new('RGB', (W, H), (16, 18, 40))
    draw = ImageDraw.Draw(card)
    for y in range(H):  # night-blue to plum
        t = y / H
        draw.line([(0, y), (W, y)], fill=(int(16 + 30 * t), int(18 + 4 * t), int(44 + 16 * t)))
    draw.rounded_rectangle((24, 24, W - 24, H - 24), radius=42, outline=(196, 170, 255), width=10)
    # hanging folds, like a curtain
    for i, x in enumerate(range(90, W - 150, 100)):
        draw.polygon([(x, 250), (x + 80, 250), (x + 58, 370 + 30 * (i % 2)), (x + 22, 370 + 30 * (i % 2))],
                     fill=(92, 70, 150) if i % 2 else (116, 92, 180))
    draw.rectangle((60, 236, W - 60, 256), fill=(196, 170, 255))
    draw.text((W / 2, 118), 'VEIL MARKER', font=font(92, True), fill=(255, 255, 255), anchor='mm')
    draw.text((W / 2, 196), 'stand-in  -  VL-SS01/T01', font=font(36), fill=(196, 170, 255), anchor='mm')
    y = 450
    body = font(36)
    for rule in VEIL_RULES:
        draw.ellipse((68, y + 14, 86, y + 32), fill=(196, 170, 255))
        for line in textwrap.wrap(rule, 38):
            draw.text((110, y), line, font=body, fill=(255, 255, 255))
            y += 48
        y += 26
    assert y < H - 120, y
    draw.text((W / 2, H - 80), 'Unofficial translation. Can\'t be put into a deck.', font=font(30),
              fill=(196, 170, 255), anchor='mm')
    card.save(Path(__file__).parent / 'assets' / 'veil_marker_standin.png')


if __name__ == '__main__':
    veil_marker()
