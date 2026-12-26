"""Draws the board pictures in assets/: the see-through zone layer and the plain background.

Run by hand after changing the layout:  python3 make_mat.py
(one zone layer per player colour, plus the plain background)
The table script (table_mat.lua) shows the zone layer on top of any playmat picture.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 2400, 1400
ASSETS = Path(__file__).with_name('assets')

GOLD, BLUE, TEAL, RED = (226, 186, 102), (110, 156, 255), (80, 214, 195), (235, 90, 90)
WHITE, DARK = (232, 238, 250), (9, 13, 24)
FILL = DARK + (150,)  # see-through, so the playmat picture shows but cards stay readable

ROW1, ROW2 = (408, 722), (768, 1082)
TOP = (98, 322)  # crest, removed and trigger are each the size of a card turned sideways
# name -> (left, right, top, bottom, colour, label)
ZONES = {
    'crest': (40, 354, *TOP, GOLD, 'CREST'),
    'order': (390, 860, 58, 372, GOLD, 'ORDER ZONE'),
    'removed': (1696, 2010, *TOP, GOLD, 'REMOVED'),
    'trigger': (2046, 2360, *TOP, GOLD, 'TRIGGER\nZONE'),
    'energy': (40, 264, *ROW1, GOLD, 'ENERGY'),
    'front_left': (698, 922, *ROW1, TEAL, ''),
    'front_right': (1478, 1702, *ROW1, TEAL, ''),
    'deck': (1833, 2057, *ROW1, BLUE, 'DECK'),
    'ride': (2113, 2337, *ROW1, GOLD, 'RIDE\nDECK'),
    'g': (40, 264, *ROW2, GOLD, 'G ZONE'),
    'back_left': (698, 922, *ROW2, TEAL, ''),
    'back_center': (1088, 1312, *ROW2, TEAL, ''),
    'back_right': (1478, 1702, *ROW2, TEAL, ''),
    'drop': (1833, 2057, *ROW2, BLUE, 'DROP'),
    'bind': (2113, 2337, *ROW2, GOLD, 'BIND'),
}
GUARD = (903, 83, 1498, 348)
# wide enough for cards turned sideways, and level with the two card rows
DAMAGE = (312, 408, 626, 1082)


def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf', size)


def text(draw, xy, value, size, colour=WHITE):
    draw.multiline_text(xy, value, font=font(size), fill=colour + (255,), anchor='mm',
                        align='center', stroke_width=3, stroke_fill=DARK + (255,))


def vanguard_points(inset=0):
    left, right, top, bottom, cut = 955 + inset, 1445 - inset, 403 + inset, 727 - inset, 55 - inset // 3
    return [(left + cut, top), (right - cut, top), (right, top + cut), (right, bottom - cut),
            (right - cut, bottom), (left + cut, bottom), (left, bottom - cut), (left, top + cut)]


# outer border of each player's mat
SEATS = {'white': (238, 238, 238), 'red': (232, 72, 72), 'blue': (64, 150, 255), 'yellow': (250, 214, 56)}


def zone_layer(border=GOLD):
    layer = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))

    # soft glow behind the two special shapes
    glow = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(glow)
    pen.ellipse(GUARD, outline=BLUE + (255,), width=16)
    pen.line(vanguard_points() + [vanguard_points()[0]], fill=RED + (255,), width=18, joint='curve')
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14)))

    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((16, 16, WIDTH - 16, HEIGHT - 16), radius=28, outline=border + (255,), width=12)
    draw.ellipse(GUARD, fill=FILL, outline=BLUE + (255,), width=6)
    draw.polygon(vanguard_points(), fill=FILL)
    draw.line(vanguard_points() + [vanguard_points()[0]], fill=RED + (255,), width=7, joint='curve')
    inner = vanguard_points(12)
    draw.line(inner + [inner[0]], fill=RED + (150,), width=3)

    for left, right, top, bottom, colour, label in ZONES.values():
        draw.rounded_rectangle((left, top, right, bottom), radius=18, fill=FILL,
                               outline=colour + (255,), width=6)
        draw.rounded_rectangle((left + 10, top + 10, right - 10, bottom - 10), radius=11,
                               outline=colour + (170,), width=2)
        if label:
            text(draw, ((left + right) / 2, (top + bottom) / 2), label, 32)

    left, top, right, bottom = DAMAGE
    draw.rounded_rectangle(DAMAGE, radius=18, fill=FILL, outline=RED + (255,), width=6)
    text(draw, ((left + right) / 2, top + 36), 'DAMAGE', 32)
    for number in range(6):
        y = top + 122 + number * 98
        text(draw, (left + 32, y), str(number + 1), 36, RED)
        draw.line((left + 16, y + 42, right - 16, y + 42), fill=RED + (140,), width=3)
    return layer


def background():
    image = Image.new('RGB', (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    for y in range(HEIGHT):
        mix = y / (HEIGHT - 1)
        draw.line((0, y, WIDTH, y), fill=(round(14 + 14 * mix), round(19 + 31 * mix), round(36 + 45 * mix)))
    return image


if __name__ == '__main__':
    ASSETS.mkdir(exist_ok=True)
    for seat, colour in SEATS.items():
        zone_layer(colour).save(ASSETS / f'mat_zones_{seat}.png')
    background().save(ASSETS / 'mat_background.png')
