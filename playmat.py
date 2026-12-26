"""Turns a picture link into a playmat picture for Tabletop Simulator.

The table script uses this only when the free image relay refuses a website. TTS needs
a JPEG or PNG and a mat is 2400x1400, so the picture is converted and cropped here.
render() raises ValueError with a message the player can be shown.
"""
import http.client
import io
import ipaddress
import re
import socket
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, ImageOps

SIZE = (2400, 1400)
MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 30_000_000  # the free server has little memory
BACKDROP = (13, 20, 36)  # shows through see-through pictures
USER_AGENT = 'Mozilla/5.0 (compatible; VanguardPlaymat/1.0)'

NOT_A_PICTURE = 'That link is not a picture. Right-click the picture itself and choose Copy image address.'
TOO_BIG = 'That picture is too big. Pick a smaller one.'

_lock = threading.Lock()
_recent = {}


def unwrap(link):
    """A Google result link carries the picture's own address inside it."""
    link = link.strip()
    parts = urlsplit(link)
    host = (parts.hostname or '').lower()
    if re.fullmatch(r'(www\.)?google(\.[a-z]{2,3}){1,2}', host) and parts.path in ('/imgres', '/url'):
        query = parse_qs(parts.query)
        for key in ('imgurl', 'url', 'q'):
            inside = query.get(key, [''])[0]
            if inside.startswith(('http://', 'https://')):
                return inside
    return link


def check_address(link):
    """Only ordinary public web addresses: this server must never fetch private ones."""
    try:
        parts = urlsplit(link)
        port = parts.port
    except ValueError:
        raise ValueError('That is not a web link.') from None
    if parts.scheme not in ('http', 'https') or not parts.hostname or port not in (None, 80, 443):
        raise ValueError('That is not a web link.')
    try:
        found = socket.getaddrinfo(parts.hostname, port or 443, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        raise ValueError('That website could not be found.') from None
    if not all(ipaddress.ip_address(entry[4][0]).is_global for entry in found):
        raise ValueError('That is not a public web address.')


class _CheckedRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_address(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(link):
    link = quote(link, safe=":/?#[]@!$&'()*+,;=%")  # spaces and accents in file names
    check_address(link)
    request = Request(link, headers={'User-Agent': USER_AGENT, 'Accept': 'image/*,*/*;q=0.8'})
    try:
        with build_opener(_CheckedRedirects).open(request, timeout=25) as response:
            data = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise ValueError(f'That website will not let the picture be downloaded (error {exc.code}). '
                         'Pick another copy of it.') from None
    except (URLError, OSError, http.client.HTTPException):
        raise ValueError('That website did not answer. Try again, or pick another copy.') from None
    if len(data) > MAX_BYTES:
        raise ValueError(TOO_BIG)
    return data


def convert(data):
    """Any picture Pillow can read, as a 2400x1400 JPEG cropped from the middle."""
    try:
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise ValueError(TOO_BIG)
        image.draft('RGB', (SIZE[0], SIZE[0]))  # big JPEGs are read smaller, to save memory
        image = ImageOps.exif_transpose(image)
        if image.mode in ('RGBA', 'LA', 'PA') or 'transparency' in image.info:
            flat = Image.new('RGBA', image.size, BACKDROP + (255,))
            flat.alpha_composite(image.convert('RGBA'))
            image = flat
        mat = ImageOps.fit(image.convert('RGB'), SIZE, Image.LANCZOS)
    except Image.DecompressionBombError:
        raise ValueError(TOO_BIG) from None
    except (OSError, SyntaxError):
        raise ValueError(NOT_A_PICTURE) from None
    out = io.BytesIO()
    mat.save(out, 'JPEG', quality=90)
    return out.getvalue()


def render(link):
    """The mat picture for a link. Recent ones are kept, so every player gets them quickly."""
    link = unwrap(link)
    with _lock:
        if link not in _recent:
            jpeg = convert(download(link))
            if len(_recent) >= 6:
                _recent.pop(next(iter(_recent)))
            _recent[link] = jpeg
        return _recent[link]
