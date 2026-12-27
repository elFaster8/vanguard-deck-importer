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
# wide enough for cards turned sideways, and level with the two card rows
DAMAGE = (312, 408, 626, 1082)


def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf', size)


def text(draw, xy, value, size, colour=WHITE):
    draw.multiline_text(xy, value, font=font(size), fill=colour + (255,), anchor='mm',
                        align='center', stroke_width=3, stroke_fill=DARK + (255,))


# outer border of each player's mat
SEATS = {'white': (238, 238, 238), 'red': (232, 72, 72), 'blue': (64, 150, 255), 'yellow': (250, 214, 56)}


# the ornate circle design, in place of a box, for every unit and guardian circle
# name -> (colour, centre x, centre y, width, height)
CIRCLE_RED, CIRCLE_GREEN, CIRCLE_BLUE = (245, 72, 72), (72, 222, 122), (84, 156, 255)
CIRCLES = {
    'guard': (CIRCLE_BLUE, 1200, 212, 620, 324),
    'front_left': (CIRCLE_GREEN, 810, 565, 330, 334),
    'front_right': (CIRCLE_GREEN, 1590, 565, 330, 334),
    'back_left': (CIRCLE_GREEN, 810, 925, 330, 334),
    'back_center': (CIRCLE_GREEN, 1200, 925, 330, 334),
    'back_right': (CIRCLE_GREEN, 1590, 925, 330, 334),
    # same size as a rear-guard circle; the table script's vanguard area stays wide for legion and arms
    'vanguard': (CIRCLE_RED, 1200, 565, 330, 334),
}


DIM = 0.42  # how strong the circle lines are: full strength glared in the game and fought with the cards


def circle(layer, colour, x, y, width, height):
    """assets/circle.png in another colour, centred on (x, y), with a soft glow."""
    lines = Image.open(ASSETS / 'circle.png').convert('RGBA').getchannel('A')
    lines = lines.point(lambda a: min(255, a * 2)).filter(ImageFilter.MaxFilter(3))
    lines = lines.resize((width, height), Image.LANCZOS)
    where = (round(x - width / 2), round(y - height / 2))
    glow = lines.filter(ImageFilter.GaussianBlur(5)).point(lambda a: round(a * 0.14))
    for mask in (glow, lines.point(lambda a: round(a * DIM))):
        flat = Image.new('RGBA', mask.size, colour + (0,))
        flat.putalpha(mask)
        layer.alpha_composite(flat, where)


# small round buttons at the bottom left; the table script lays unseen buttons exactly over them
# name -> (centre x, centre y, ring colour); ICON_SIZE is the diameter
ICON_SIZE = 84
ICONS = {
    'draw': (105, 1305, (72, 222, 122)),
    'look': (205, 1305, (110, 156, 255)),
    'bottom': (305, 1305, GOLD),
}


def icon(layer, name, x, y, ring):
    """Drawn four times too big and shrunk, so the edges come out smooth."""
    size = ICON_SIZE * 4
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((2, 2, size - 3, size - 3), fill=(22, 31, 54, 255), outline=ring + (255,), width=20)
    ink = WHITE + (255,)
    if name == 'draw':  # a card with a plus on it
        draw.rounded_rectangle((102, 62, 234, 274), radius=20, fill=ink)
        cut = (22, 31, 54, 255)
        draw.line((168, 130, 168, 206), fill=cut, width=26)
        draw.line((130, 168, 206, 168), fill=cut, width=26)
    elif name == 'look':  # a magnifying glass
        draw.ellipse((72, 72, 218, 218), outline=ink, width=26)
        draw.line((200, 200, 262, 262), fill=ink, width=36)
        draw.ellipse((244, 244, 280, 280), fill=ink)
    else:  # an arrow down to the bottom of a pile
        draw.line((168, 62, 168, 170), fill=ink, width=30)
        draw.polygon(((110, 150), (226, 150), (168, 218)), fill=ink)
        draw.rounded_rectangle((92, 236, 244, 260), radius=10, fill=ink)
        draw.rounded_rectangle((112, 272, 224, 290), radius=8, fill=ink)
    layer.alpha_composite(image.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS),
                          (x - ICON_SIZE // 2, y - ICON_SIZE // 2))


def zone_layer(border=GOLD):
    layer = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))

    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((16, 16, WIDTH - 16, HEIGHT - 16), radius=28, outline=border + (255,), width=12)
    for spot in CIRCLES.values():
        circle(layer, *spot)
    draw = ImageDraw.Draw(layer)

    for name, (left, right, top, bottom, colour, label) in ZONES.items():
        if name in CIRCLES:
            continue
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
    for name, spot in ICONS.items():
        icon(layer, name, *spot)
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
