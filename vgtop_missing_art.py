"""Simple, unmistakable preview faces for VGTopDecks cards without published art.

This never substitutes another Vanguard card's illustration.
"""
from functools import lru_cache
from io import BytesIO
from urllib.parse import quote, parse_qs, urlsplit
import os
import re
from PIL import Image, ImageDraw, ImageFont

# Render sets RENDER_EXTERNAL_URL to each service's own address, so the test
# and live servers each make picture links that point to themselves.
PUBLIC_BASE = os.environ.get("RENDER_EXTERNAL_URL",
                             "https://vanguard-deck-importer.onrender.com").rstrip("/")
PUBLIC_HOST = urlsplit(PUBLIC_BASE).hostname
CODE_PATTERN = re.compile(r"[A-Z0-9-]{1,40}/[A-Z0-9-]{1,40}", re.I)
WIDTH, HEIGHT = 720, 1040

def _validate(code, name, kind):
    if not isinstance(code, str) or not CODE_PATTERN.fullmatch(code):
        raise ValueError("Invalid card number for missing-art placeholder.")
    if (not isinstance(name, str) or not 1 <= len(name) <= 200 or
            any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError("Invalid card name for missing-art placeholder.")
    if (not isinstance(kind, str) or len(kind) > 50 or
            any(ord(c) < 32 or ord(c) == 127 for c in kind)):
        raise ValueError("Invalid card type for missing-art placeholder.")

def make_url(code: str, name: str, kind: str = ""):
    _validate(code, name, kind)
    return (PUBLIC_BASE + "/placeholder?code=" + quote(code, safe="")
            + "&name=" + quote(name, safe="")
            + "&kind=" + quote(kind, safe=""))

def parse_url(url):
    u = urlsplit(url)
    expected = urlsplit(PUBLIC_BASE)
    if (u.scheme != "https" or u.hostname != expected.hostname or
            u.username or u.password or u.port or u.path != "/placeholder" or u.fragment):
        raise ValueError("Invalid placeholder image host or path.")
    q = parse_qs(u.query, keep_blank_values=True, strict_parsing=True)
    if set(q) != {"code", "name", "kind"} or any(len(vals) != 1 for vals in q.values()):
        raise ValueError("Invalid placeholder image fields.")
    code, name, kind = q["code"][0], q["name"][0], q["kind"][0]
    _validate(code, name, kind)
    return code, name, kind

def _font(size, bold=False):
    fname = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(fname, size)
    except OSError:
        return ImageFont.load_default()

def _wrapped(text, draw, font, max_width, max_lines=5):
    words = text.split()
    lines, current = [], ""
    for word in words:
        proposal = (current + " " + word).strip()
        if draw.textbbox((0, 0), proposal, font=font)[2] <= max_width:
            current = proposal
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:max_lines]

@lru_cache(maxsize=200)
def render_png(code, name, kind=""):
    _validate(code, name, kind)
    im = Image.new("RGB", (WIDTH, HEIGHT), (24, 31, 47))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((24, 24, WIDTH-24, HEIGHT-24), radius=28,
                        fill=(33, 43, 64), outline=(237, 161, 70), width=6)
    d.rounded_rectangle((47, 52, WIDTH-47, 142), radius=15, fill=(134, 58, 44))
    title_font = _font(33, bold=True)
    d.text((WIDTH//2, 96), "ARTWORK NOT AVAILABLE", font=title_font,
           fill=(255, 241, 214), anchor="mm")
    d.text((WIDTH//2, 201), "VGTopDecks test placeholder",
           font=_font(25), fill=(192, 202, 219), anchor="mm")
    name_font = _font(45, bold=True)
    lines = _wrapped(name, d, name_font, WIDTH-120, max_lines=6)
    y = 285
    for line in lines:
        d.text((WIDTH//2, y), line, font=name_font, fill=(252, 252, 249), anchor="mm")
        y += 67
    d.line((70, 717, WIDTH-70, 717), fill=(237, 161, 70), width=3)
    d.text((WIDTH//2, 783), code, font=_font(38, bold=True),
           fill=(250, 208, 131), anchor="mm")
    if kind:
        d.text((WIDTH//2, 840), kind[:50], font=_font(27),
               fill=(210, 219, 236), anchor="mm")
    d.text((WIDTH//2, 927), "HOVER FOR ENGLISH ABILITIES",
           font=_font(28, bold=True), fill=(238, 244, 250), anchor="mm")
    d.text((WIDTH//2, 973), "No substitute card art used",
           font=_font(22), fill=(180, 191, 207), anchor="mm")
    output = BytesIO()
    im.save(output, "PNG", optimize=True)
    return output.getvalue()
