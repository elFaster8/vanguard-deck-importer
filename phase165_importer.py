"""Phase 17.2 English-readability beta, based on working Phase 16.5 art / 17.1 bridge.

Direct-image experiment only. Browser/Python image success does not guarantee
TTS can fetch every URL. Run in TTS to confirm before treating it as reliable.
Based on working Phase 16.2 importer; DeeDee parsing, English text, G decks,
crests, and top-card stack tooltip remain unchanged.
"""
import io
import json
import sys
import re
import time
import uuid
import html
import shutil
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, quote, urlencode, urljoin
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial

from PIL import Image, ImageDraw, ImageFilter

import name_fallback
import tokens
import vgtop_text

ROOT = Path(__file__).resolve().parent
RAW_ASSETS = ROOT / 'phase161_raw_assets'
RAW_ASSETS.mkdir(exist_ok=True)
FINAL_ASSETS = ROOT / 'phase161_final_assets'
FINAL_ASSETS.mkdir(exist_ok=True)
PORT = 18856
HOST = f'http://127.0.0.1:{PORT}'

EN_DOMAIN = 'https://decklog-en.bushiroad.com'
JP_SITE_HOST = 'decklog.bushiroad.com'  # the Japanese Deck Log website
EN_DEFAULT = 'https://decklog-en.bushiroad.com/view/2JBQD'
JP_DEFAULT = 'https://www.vanguarddeedee-atlas.com/decks/75a1e342-8529-48c3-93c3-23f31e131626'
TRANSLATION_MAX = 1800
PATTERN = re.compile(r'^\s*(\d+)\s+([A-Za-z0-9-]+/[A-Za-z0-9]+)\s+(.+?)\s*$')

# Direct command-line imports can ask for genuinely unknown section layouts.
# The TTS bridge / Render backend is non-interactive: it must NEVER call input().
INTERACTIVE_MODE = True


# ----------------------------- shared helpers -----------------------------

def fetch(url: str, limit=15_000_000, method='GET', referer=None, accept=None, timeout=25) -> bytes:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    }
    if accept:
        headers['Accept'] = accept
    elif method == 'POST':
        headers['Accept'] = 'application/json, text/plain, */*'
    else:
        headers['Accept'] = 'image/avif,image/webp,image/png,image/*,*/*;q=0.8'
    if referer:
        headers.update({'Origin': f'{urlparse(referer).scheme}://{urlparse(referer).netloc}', 'Referer': referer})
    req = Request(url, data=b'' if method == 'POST' else None, method=method, headers=headers)
    with urlopen(req, timeout=timeout) as r:
        body = r.read(limit + 1)
        if len(body) > limit:
            raise ValueError(f'Response too large from {url}')
        return body


def guid():
    return uuid.uuid4().hex[:6]


def tform(x=0.0):
    return {
        'posX': float(x), 'posY': 1.1, 'posZ': 0.0,
        'rotX': 0.0, 'rotY': 180.0, 'rotZ': 0.0,
        'scaleX': 1.0, 'scaleY': 1.0, 'scaleZ': 1.0,
    }


def save_folder() -> Path:
    paths = [
        Path.home() / 'OneDrive' / 'Documentos' / 'My Games' / 'Tabletop Simulator' / 'Saves' / 'Saved Objects',
        Path.home() / 'Documents' / 'My Games' / 'Tabletop Simulator' / 'Saves' / 'Saved Objects',
    ]
    for p in paths:
        if p.exists():
            return p
    raise FileNotFoundError('TTS Saved Objects folder not found.')


# Source is a photograph of an authentic blue Vanguard card reverse.
# We extract only the actual card (no table/background) and scale it to TTS.
# Downloaded on your PC at first use; copyright artwork is not bundled in the ZIP.
BACK_SOURCE_CANDIDATES = [
    ('https://totalcards.net/cdn/shop/files/02_19.jpg?v=1711235146', (0.184, 0.047, 0.837, 0.986)),
    ('https://totalcards.net/cdn/shop/files/02_19.jpg', (0.184, 0.047, 0.837, 0.986)),
]
OFFICIAL_BACK_REFERENCE = 'https://s3-ap-northeast-1.amazonaws.com/bushiroad-com/c9039094-6fec-4632-95ba-41199be82187.png'


def crop_standard_back(source_image: Image.Image, box):
    im = source_image.convert('RGB')
    w, h = im.size
    if min(w, h) < 250:
        raise ValueError(f'Card-back source is too small: {w}x{h}')
    x0, y0, x1, y1 = box
    extracted = im.crop((round(w*x0), round(h*y0), round(w*x1), round(h*y1)))
    if not (0.59 < extracted.width / extracted.height < 0.79):
        raise ValueError(f'Card-back crop not portrait proportion: {extracted.size}')
    return extracted.resize((700, 1020), Image.Resampling.LANCZOS).filter(
        ImageFilter.UnsharpMask(radius=1.1, percent=105, threshold=2)
    )


def make_back(path: Path):
    """Create a full-portrait TTS back from an authentic physical Vanguard card.

    No generated placeholder fallback: fail with clear instructions if the source
    cannot be fetched, to avoid silently returning a misleading card back.
    """
    if path.exists():
        try:
            with Image.open(path) as check:
                if check.width >= 350 and check.height >= 510 and check.height > check.width:
                    return
        except (OSError, ValueError):
            pass
        print('Removing invalid cached back image:', path, flush=True)
        path.unlink(missing_ok=True)

    # User can opt to supply an image of the true card reverse directly.
    custom = ROOT / 'vanguard_back_source.png'
    if custom.exists():
        with Image.open(custom) as im:
            image = im.convert('RGB')
            w, h = image.size
            if w < 300 or h < 430 or not 0.58 <= w/h <= 0.79:
                raise ValueError('vanguard_back_source.png must be a complete, portrait card back (about 350x510 or 700x1020).')
            image = image.resize((700, 1020), Image.Resampling.LANCZOS)
            image.save(path, 'PNG')
        print('Official card back loaded from local vanguard_back_source.png.', flush=True)
        return

    errors = []
    for url, crop_box in BACK_SOURCE_CANDIDATES:
        try:
            raw = fetch(url, limit=12_000_000)
            with Image.open(io.BytesIO(raw)) as im:
                back = crop_standard_back(im, crop_box)
                back.save(path, 'PNG')
            print('Authentic Vanguard blue back sourced from:', url, flush=True)
            print('Back prepared at 700 x 1020 pixels.', flush=True)
            return
        except Exception as exc:
            errors.append(f'{url}: {type(exc).__name__} {str(exc)[:120]}')

    print('The automatic card-back source could not be downloaded.', flush=True)
    for item in errors:
        print('  -', item, flush=True)
    raise RuntimeError('No authentic card back image is available. See README.txt: supply a portrait image named vanguard_back_source.png and retry. No incomplete deck will be saved.')


def safe_name(prefix: str, code: str) -> str:
    code = re.sub(r'[^A-Za-z0-9_.-]', '_', code)
    return f'{prefix}_{code}.png'


def raw_asset_path(prefix: str, code: str) -> Path:
    return RAW_ASSETS / safe_name(prefix, code)


def final_asset_path(prefix: str, code: str) -> Path:
    return FINAL_ASSETS / safe_name(prefix, code)


def normalize_landscape(base: Image.Image) -> Image.Image:
    """Rotate landscape artwork into card portrait orientation with no empty borders.

    For TTS, the card object itself is rotated 90 degrees on the table so the
    illustration reads horizontally at normal physical card scale.
    """
    im = base.convert('RGB')
    return im.rotate(90, expand=True) if im.width > im.height else im


def enhance_art(base_im: Image.Image, mode: str = 'adaptive') -> tuple[Image.Image, str]:
    """Upscale and sharpen cards for TTS readability.

    Returns: (final_image, mode_label)
    """
    base = normalize_landscape(base_im)
    w, h = base.size

    if mode == 'adaptive':
        if h <= 540:
            scale = 3
            label = '3x Lanczos + mild sharpen + targeted text sharpen'
            base_radius, base_percent = 1.4, 135
            text_radius, text_percent = 1.0, 170
        elif h <= 800:
            scale = 2
            label = '2x Lanczos + gentle sharpen + targeted text sharpen'
            base_radius, base_percent = 1.2, 120
            text_radius, text_percent = 0.9, 145
        else:
            scale = 1
            label = 'native resolution + gentle targeted text sharpen'
            base_radius, base_percent = 1.0, 105
            text_radius, text_percent = 0.8, 125
    else:
        scale = 3
        label = mode
        base_radius, base_percent = 1.4, 135
        text_radius, text_percent = 1.0, 170

    if scale != 1:
        up = base.resize((base.width * scale, base.height * scale), Image.Resampling.LANCZOS)
    else:
        up = base.copy()

    baseline = up.filter(ImageFilter.UnsharpMask(radius=base_radius, percent=base_percent, threshold=2))

    # Extra sharpening only around the lower rules text area.
    box_top = int(up.height * 0.675)
    box_bottom = int(up.height * 0.875)
    mask = Image.new('L', baseline.size, 0)
    brush = ImageDraw.Draw(mask)
    brush.rectangle((0, box_top, baseline.width, box_bottom), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=max(8, int(up.height * 0.01))))

    enhanced = baseline.filter(ImageFilter.UnsharpMask(radius=text_radius, percent=text_percent, threshold=2))
    targeted = Image.composite(enhanced, baseline, mask)
    return targeted, label


class TranslationParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignore = 0
        self.heading = False
        self.hbuf = []
        self.active = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript'):
            self.ignore += 1
        if self.ignore:
            return
        if tag in ('h1', 'h2', 'h3'):
            self.heading = True
            self.hbuf = []
        if tag in ('p', 'div', 'li', 'br') and self.active:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript') and self.ignore:
            self.ignore -= 1
            return
        if self.ignore:
            return
        if tag in ('h1', 'h2', 'h3') and self.heading:
            heading = ' '.join(self.hbuf).strip().lower()
            if 'english translation' in heading:
                self.active = True
            elif self.active:
                self.active = False
            self.heading = False
        if tag in ('p', 'li') and self.active:
            self.parts.append('\n')

    def handle_data(self, data):
        if self.ignore:
            return
        if self.heading:
            self.hbuf.append(data)
        elif self.active:
            self.parts.append(data)


# ----------------------------- English source -----------------------------

def en_code_from_input(value: str) -> str:
    value = value.strip() or EN_DEFAULT
    if re.fullmatch(r'[A-Za-z0-9]{4,12}', value):
        return value.upper()
    u = urlparse(value)
    if u.scheme != 'https' or u.hostname not in ('decklog-en.bushiroad.com', JP_SITE_HOST):
        raise ValueError('Use the official English Deck Log link or its code.')
    m = re.fullmatch(r'/(?:[a-z]{2}/)?view/([A-Za-z0-9]{4,12})/?', u.path)
    if not m:
        raise ValueError('Expected a link like https://decklog-en.bushiroad.com/view/2JBQD')
    return m.group(1).upper()


def get_en_deck(code: str):
    # Deck Log sometimes refuses (403) for a short while; wait and ask again.
    for wait in (3, 8, None):
        try:
            raw = fetch(f'{EN_DOMAIN}/system/app/api/view/{code}', 4_000_000, 'POST', f'{EN_DOMAIN}/view/{code}')
            break
        except Exception as exc:
            if wait is None or getattr(exc, 'code', None) != 403:
                raise
            print(f'Deck Log refused the request (403); trying again in {wait} s.', flush=True)
            time.sleep(wait)
    data = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('API did not return a deck object.')
    (ROOT / 'phase161_api_report_en.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def parse_section(value):
    if not isinstance(value, list):
        return []
    rows = []
    for item in value:
        if not isinstance(item, dict):
            continue
        code = item.get('card_number')
        qty = item.get('num', item.get('n_num'))
        if not code or qty is None:
            continue
        try:
            qty = int(qty)
        except (TypeError, ValueError):
            raise ValueError(f'Non-integer quantity for {code}')
        if qty < 1 or qty > 99:
            raise ValueError(f'Invalid quantity {qty} for {code}')
        grade = str(item.get('grade', '')).strip()
        if re.fullmatch(r'[0-5]', grade):
            vgtop_text.DECK_GRADES[str(code).strip().upper()] = int(grade)
        rows.append({
            'code': str(code),
            'qty': qty,
            'name': str(item.get('name') or code),
            'img': str(item.get('img') or ''),
            'lang': 'en',
        })
    return rows


def choose_en_zones(data):
    """Classify the 50-card main deck and the Deck Log ride section.

    Deck Log's p_list is the ride deck. Do not ask an in-game user to choose
    between p_list and sub_list when a G deck happens to contain 4-5 cards.
    """
    sections = {k: parse_section(data.get(k)) for k in
                ('list', 'sub_list', 'p_list', 's_list2', 's_list3')}
    summary = {k: {'entries': len(v), 'total': sum(x['qty'] for x in v),
                   'examples': [f'{x["code"]} ({x["qty"]})' for x in v[:5]]}
               for k, v in sections.items()}
    (ROOT / 'phase161_zone_report_en.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print('Deck API section summary:', flush=True)
    for k, meta in summary.items():
        print(f'  {k}: {meta["total"]} cards / {meta["entries"]} entries; '
              + ', '.join(meta['examples']), flush=True)
    main = sections['list']
    if sum(x['qty'] for x in main) != 50:
        raise ValueError('Main list is not 50 cards; see phase161_zone_report_en.json.')

    candidates = [(k, v) for k, v in sections.items()
                  if k != 'list' and 4 <= sum(x['qty'] for x in v) <= 5]
    # Standard Deck Log API: p_list is the ride deck. That takes priority even
    # if a small G deck or another auxiliary pile has 4 or 5 cards too.
    ride = sections['p_list']
    if 4 <= sum(x['qty'] for x in ride) <= 5:
        print(f'Ride deck selected automatically: p_list ({sum(r["qty"] for r in ride)} cards).', flush=True)
        return main, ride, 'p_list'
    if len(candidates) == 1:
        k, ride = candidates[0]
        print(f'Ride deck selected: {k} ({sum(r["qty"] for r in ride)} cards).', flush=True)
        return main, ride, k
    if not candidates:
        raise ValueError('No 4- or 5-card ride section found. See phase161_zone_report_en.json; no incomplete deck was saved.')
    if not INTERACTIVE_MODE:
        raise ValueError('Ambiguous ride-deck sections; cannot safely classify without a prompt. '
                         'See phase161_zone_report_en.json; no incomplete deck saved.')
    print('Multiple possible ride sections detected. Please check the card codes above.', flush=True)
    for i, (k, rows) in enumerate(candidates, 1):
        print(f' [{i}] {k}: {sum(r["qty"] for r in rows)} cards')
    selection = input('Which section is the actual ride deck? Type its number: ').strip()
    if not selection.isdigit() or not 1 <= int(selection) <= len(candidates):
        raise ValueError('Ride deck selection cancelled. No incomplete deck saved.')
    k, ride = candidates[int(selection)-1]
    return main, ride, k


def detect_en_gdeck(data, chosen):
    """Classify recognized Deck Log G sections with NO card-count condition.

    Deck Log Standard uses p_list for the ride deck and sub_list for G units.
    A named g_list/g_deck/g_zone is also accepted. Any positive quantity is
    retained in the G zone; zero cards means that no G zone is spawned.
    Unknown nonempty sections are NOT silently misidentified as G units.
    """
    explicit_g_keys = ('g_list', 'g_deck', 'gdeck', 'g_zone', 'gzone', 'gList')
    auxiliary_keys = explicit_g_keys + ('sub_list', 'p_list', 's_list2', 's_list3')
    g_rows = []
    unknown = []
    for key in auxiliary_keys:
        if key == chosen:
            continue
        rows = parse_section(data.get(key))
        if not rows:
            continue
        if key in explicit_g_keys or (key == 'sub_list' and chosen == 'p_list'):
            g_rows.extend(rows)
            print(f'G zone: {sum(x["qty"] for x in rows)} cards from {key}.', flush=True)
        else:
            unknown.append((key, sum(x['qty'] for x in rows)))
    if unknown:
        detail = ', '.join(f'{key} ({count} cards)' for key, count in unknown)
        raise ValueError(f'Unrecognized extra deck sections: {detail}. '
                         'Cannot classify those sections safely; no incomplete deck saved.')
    if not g_rows:
        print('No G deck section (G zone empty).', flush=True)
    return g_rows


def en_candidate_urls(path: str, code: str):
    """Try Deck Log's path and conservative variants derived from printed card number.

    These are candidate URLs, not verified card images. Each is checked on download.
    """
    prefix = 'https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/'
    options = []
    if path and path.lower() != 'none':
        path = path.lstrip('/')
        if '..' not in path.split('/') and re.fullmatch(r'[A-Za-z0-9_./-]+', path):
            options.append(path)
            if path.lower().endswith('-rt.png'):
                options.append(path[:-7] + '.png')
            # Some Deck Log set-folder names don't reflect the printed card number.
            if '/' in path:
                folder, filename = path.rsplit('/', 1)
                card_set = code.split('/')[0].lower().replace('-', '')
                options.append(card_set + '/' + filename)

    # Official printed-card-number convention (works for many cards, not all).
    matched = re.match(r'^([A-Za-z0-9-]+)/([A-Za-z0-9-]+?)(?:EN)?$', code, re.I)
    if matched:
        folder = matched.group(1).lower().replace('-', '')
        num = matched.group(2).lower()
        # The official site cares about capitals and is not consistent about them
        # (dbt11_fr11.png, but dbt08_FR21.png), so try both.
        for spelled in dict.fromkeys((num, num.upper())):
            options.append(f'{folder}/{folder}_{spelled}.png')
            options.append(f'{folder}/{folder}_{spelled}-rt.png')

    # Start Up Trial Decks share a product directory on Bushiroad's site.
    if re.match(r'^DZ-TD0[1-6]/', code, re.I):
        m = re.search(r'/([0-9]{3})', code)
        if m:
            short = code.split('/')[0].lower().replace('-', '')
            options.append(f'dztd01-06/{short}_{m.group(1)}.png')

    return list(dict.fromkeys(prefix + option for option in options))


def en_card_page_candidates(code: str):
    page = 'https://en.cf-vanguard.com/cardlist/?' + urlencode({'cardno': code})
    try:
        raw = fetch(page, 2_500_000, accept='text/html,*/*;q=0.8')
        parser = CardImageParser()
        parser.feed(raw.decode('utf-8', 'replace'))
        return list(dict.fromkeys(urljoin(page, x) for x in parser.urls))
    except Exception:
        return []


def en_known_equivalent_urls(row):
    """Explicit, name-checked alternative printings for common shared crests.

    Only an equivalent card with identical rules should be inserted automatically.
    """
    name = str(row.get('name') or '').strip().lower()
    number = str(row.get('code') or '').upper()
    if number == 'D-BT08/FR14EN':
        # No picture found for this frame rare; D-BT08/041EN is the same card.
        return ['https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/dbt08/dbt08_041.png']
    if name == 'energy generator' and number != 'DZ-SS09/005EN':
        return [
            'https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/dzss09/dzss09_005.png',
        ]
    return []




def fetch_tts_like_image(url: str, limit=12_000_000) -> bytes:
    """Use no Referer or browser cookies; check whether a bare image URL is public.

    User agent is generic because TTS/Unity exact UA differs by OS/version.
    This cannot guarantee TTS compatibility; only real TTS validates that.
    """
    from urllib.request import Request, urlopen
    req = Request(url, headers={
        'User-Agent': 'UnityPlayer/2021.3 (compatible; Vanguard-TTS-LinkTest)',
        'Accept': 'image/png,image/jpeg,image/*;q=0.8,*/*;q=0.1',
    })
    with urlopen(req, timeout=18) as response:
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError('Image exceeds maximum allowed size')
        content_type = response.headers.get('Content-Type', '').lower()
        if ('text/html' in content_type or 'application/json' in content_type):
            raise ValueError(f'Host served {content_type}, not an image')
        if urlparse(response.url).scheme != 'https':
            raise ValueError('Image redirected to a non-HTTPS URL')
        return body

# ------------------ Phase 16 shared online image resolver ------------------
# TTS clients need publicly accessible images.  Never pass file:/// or
# 127.0.0.1 URLs to saved objects. Verify the *actual* image bytes first.
JP_CARD_IMAGE_BASE = 'https://cf-vanguard.com/wordpress/wp-content/images/cardlist/'
EN_CARD_IMAGE_BASE = 'https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/'
PUBLIC_BACK_URL = OFFICIAL_BACK_REFERENCE  # Bushiroad-hosted public PNG
ALLOWED_IMAGE_HOSTS = {'tcgplayer-cdn.tcgplayer.com', 'yuubies.com', 'img.vgtopdecks.com', 'cf-vanguard.com', 'en.cf-vanguard.com',
                       's3-ap-northeast-1.amazonaws.com',
                       'img.vanguarddeedee-atlas.com', 'raw.githubusercontent.com'}
REMOTE_IMAGE_MEMO = {}
# Bushiroad remains the artwork SOURCE for both languages.
# A third-party image CDN is only used to DELIVER the same image to TTS in PNG
# format, because direct official URLs failed inside TTS in Phase 16.
import os
PUBLIC_DELIVERY = os.environ.get('VG_PUBLIC_DELIVERY', 'relay').lower()
if PUBLIC_DELIVERY not in ('relay', 'direct'):
    raise ValueError('VG_PUBLIC_DELIVERY must be relay or direct')
IMAGE_RELAY_HOST = 'wsrv.nl'
DELIVERY_MEMO = {}


def source_to_public_delivery(original_url):
    """Return accessible PNG URL; verify source and public proxy bytes.

    This checks bytes with a TTS-like User-Agent but is not a substitute for
    testing the link in the actual game with a friend.
    """
    ensure_public_https(original_url)
    if PUBLIC_DELIVERY == 'direct':
        if urlparse(original_url).path.lower().endswith('.webp'):
            raise RuntimeError('DeeDee fallback is WebP and requires PNG relay mode. Use RUN_PHASE_16_5.bat, not DIRECT mode.')
        return original_url
    if original_url in DELIVERY_MEMO:
        return DELIVERY_MEMO[original_url]
    # Public proxy ONLY fetches an allowlisted official card-image link.
    # It does not upload local images or require an account.
    from urllib.parse import quote
    endpoint = 'https://wsrv.nl/?url=' + quote(original_url, safe='') + '&output=png'
    data = fetch_tts_like_image(endpoint, limit=15_000_000)
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Image delivery relay did not return PNG bytes')
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        if min(im.size) < 180:
            raise ValueError(f'Public image too small: {im.size}')
    DELIVERY_MEMO[original_url] = endpoint
    return endpoint


# Phase 17.2: improve English card readability without altering JP artwork,
# G decks, crest rotation, or the existing public image delivery service.
# This is an image interpolation/sharpen experiment, not a higher-quality scan.
EN_IMAGE_WIDTH = 960
EN_SHARPEN = 1.0


def improved_public_english_face(original_delivery_url: str, original_width: int,
                                 original_height: int, *, landscape=False):
    """Try high-res PNG scaling and mild sharpening at the existing public relay.

    If the relay rejects parameters or fails validation, preserve the proven
    Phase 16.5 link rather than making a whole deck fail.  Landscape assets
    are intentionally not touched (Phase 16.5 crest/energy fix).
    """
    if landscape or PUBLIC_DELIVERY != 'relay':
        return original_delivery_url, 'Original public artwork (landscape/direct mode)'
    if original_width >= EN_IMAGE_WIDTH:
        return original_delivery_url, f'Already {original_width}px wide; no artificial resizing'
    parsed = urlparse(original_delivery_url)
    if parsed.hostname != IMAGE_RELAY_HOST:
        return original_delivery_url, 'Original public image (not relay)'
    from urllib.parse import parse_qs, quote
    qs = parse_qs(parsed.query)
    originals = qs.get('url', [])
    if len(originals) != 1:
        return original_delivery_url, 'Original public image (no unique source URL)'
    source = originals[0]
    ensure_public_https(source)
    url = ('https://wsrv.nl/?url=' + quote(source, safe='')
           + f'&output=png&w={EN_IMAGE_WIDTH}&sharp={EN_SHARPEN}')
    try:
        try:
            raw = fetch_tts_like_image(url, limit=15_000_000)
        except OSError:
            # A slow or busy relay: ask once more before settling for the small picture.
            time.sleep(2)
            raw = fetch_tts_like_image(url, limit=15_000_000)
        if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Relay response was not a PNG')
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            w, h = im.size
            if w != EN_IMAGE_WIDTH or h <= w or min(w, h) < 200:
                raise ValueError(f'Unexpected enhanced portrait image size {w}x{h}')
        print(f'    EN readability relay: {original_width}x{original_height} -> {w}x{h}', flush=True)
        return url, f'Upscaled to {w}x{h}, mildly sharpened (source {original_width}x{original_height})'
    except Exception as exc:
        print(f'    EN relay enhancement unavailable ({type(exc).__name__}: {str(exc)[:120]}); using Phase 16.5 art.', flush=True)
        return original_delivery_url, 'Original public image (enhancement fallback)'


def normalized_landscape_face(face_url: str, is_landscape: bool) -> str:
    """Make the PUBLIC image portrait-shaped to match standard TTS card meshes.

    The earlier local-art importer used PIL.rotate(90, expand=True) for horizontal
    Energy Generators and crests, then rotated the card object 90 degrees in TTS.
    The online-art importer inadvertently passed the *unrotated* wide picture to
    TTS. TTS sized the card mesh to that wide image, making it huge.

    wsrv.nl's positive rotation is clockwise. ro=90 leaves the top of the card on
    the right, which TTS turns back upright (seen in TTS: ro=270 came out upside
    down). This changes the URL only, not the card printing or the artwork.
    """
    if not is_landscape:
        return face_url
    from urllib.parse import parse_qs, quote
    parsed = urlparse(face_url)
    if parsed.hostname == IMAGE_RELAY_HOST:
        qs = parse_qs(parsed.query)
        originals = qs.get('url', [])
        if len(originals) != 1:
            raise ValueError('Could not retrieve original card-art URL for landscape normalization')
        original = originals[0]
    else:
        original = face_url
    ensure_public_https(original)
    # Use the same PNG delivery service that succeeded in the multiplayer test.
    plain = 'https://wsrv.nl/?url=' + quote(original, safe='') + '&output=png&ro=90'
    # Sideways cards get the same enlarge + sharpen as upright ones. The relay may
    # size the picture before turning it, so ask for the height first; width is the backup.
    bigger = [f'{plain}&{side}={EN_IMAGE_WIDTH}&sharp={EN_SHARPEN}' for side in ('h', 'w')]
    for url in bigger + [plain]:
        try:
            image_bytes = fetch_tts_like_image(url, limit=15_000_000)
            if not image_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
                raise RuntimeError('Landscape conversion failed: the public image is not PNG')
            with Image.open(io.BytesIO(image_bytes)) as im:
                im.load()
                w, h = im.size
            if h <= w or min(w, h) < 180:
                raise RuntimeError(f'Landscape conversion failed: expected portrait PNG, got {w}x{h}')
            if url != plain and w < 900:
                print(f'    Landscape enlargement gave only {w}x{h}; trying another size.', flush=True)
                continue
            print(f'    Landscape art normalized for TTS: {w}x{h} PNG (original preserved, no bands)', flush=True)
            return url
        except Exception as exc:
            if url == plain:
                raise
            print(f'    Landscape enlargement unavailable ({type(exc).__name__}: {str(exc)[:100]})', flush=True)


def ensure_deliverable_url(url):
    """Reject accidental localhost/file URLs, even if other code changes."""
    parsed = urlparse(url)
    if parsed.scheme != 'https':
        raise ValueError('Public image must be HTTPS')
    from vgtop_missing_art import PUBLIC_HOST
    if parsed.hostname == PUBLIC_HOST:
        if parsed.path == '/placeholder':
            from vgtop_missing_art import parse_url as validate_missing_art_url
            validate_missing_art_url(url)
            return url
        if parsed.path == '/catalogue-rotate':
            from vgtop_catalogue_art import validate_rotated_url
            validate_rotated_url(url)
            return url
        raise ValueError('Unsupported importer-server image path')
    if parsed.hostname == IMAGE_RELAY_HOST:
        from urllib.parse import parse_qs
        qs = parse_qs(parsed.query)
        if qs.get('output') != ['png'] or len(qs.get('url', [])) != 1:
            raise ValueError('Image delivery URL has invalid parameters')
        if 'ro' in qs and qs['ro'] != ['90']:
            raise ValueError('Unexpected rotation parameter in image delivery URL')
        if 'w' in qs and qs['w'] != [str(EN_IMAGE_WIDTH)]:
            raise ValueError('Unexpected public image output width')
        if 'h' in qs and (qs['h'] != [str(EN_IMAGE_WIDTH)] or qs.get('ro') != ['90']):
            raise ValueError('Unexpected public image output height')
        if 'sharp' in qs and qs['sharp'] != [str(EN_SHARPEN)]:
            raise ValueError('Unexpected public image sharpening strength')
        if any(k not in ('url','output','ro','w','h','sharp') for k in qs):
            raise ValueError('Unexpected image delivery parameter')
        ensure_public_https(qs['url'][0])
        return url
    return ensure_public_https(url)



def ensure_public_https(url: str) -> str:
    u = urlparse(url)
    if u.scheme != 'https' or u.hostname not in ALLOWED_IMAGE_HOSTS:
        raise ValueError(f'Not a verified official/public HTTPS card-image host: {url}')
    if u.hostname == 'img.vanguarddeedee-atlas.com':
        # Verify this is an actual DeeDee published Japanese printing, not an arbitrary URL.
        if dee_image_identity(url) is None:
            raise ValueError('Unrecognized DeeDee card image URL: ' + url)
        if not u.path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
            raise ValueError('Invalid DeeDee image type: ' + url)
    elif u.hostname == 'tcgplayer-cdn.tcgplayer.com':
        # Exact printing image URL extracted from a name+number-verified
        # public catalogue page; don't allow arbitrary CDN asset URLs.
        if (u.query or u.fragment
                or not re.fullmatch(r'/product/[0-9]{4,12}_in_1000x1000\.jpg', u.path)):
            raise ValueError('Unverified catalogue image URL: ' + url)
    elif u.hostname == 'yuubies.com':
        # Single known exact-printing retail image, matched to a public
        # DZ-BT16/001EN product listing. Not an arbitrary merchant image proxy.
        from urllib.parse import parse_qs
        if (u.path != '/cdn/shop/files/DZ-BT16_001.png'
                or u.fragment
                or parse_qs(u.query) != {'v':['1793350053'],'width':['533']}):
            raise ValueError('Unapproved retailer image URL: ' + url)
    elif u.hostname == 'raw.githubusercontent.com':
        # Only the Over Shield stand-in picture kept in this project.
        if u.query or u.fragment or not re.fullmatch(
                r'/elFaster8/vanguard-deck-importer/[0-9a-f]{40}/assets/over_shield_standin\.png', u.path):
            raise ValueError('Unapproved project image URL: ' + url)
    elif u.hostname == 'img.vgtopdecks.com':
        if u.query or u.fragment or not re.fullmatch(r'/(?:uploads/)?cards/[A-Za-z0-9._/-]+\.(?:png|jpg|jpeg|webp)', u.path, re.I):
            raise ValueError('Invalid VGTopDecks public card image URL: ' + url)
    elif not u.path.lower().endswith(('.png', '.jpg', '.jpeg')):
        raise ValueError(f'Official image URL must be PNG or JPEG: {url}')
    return url


def probe_image_url(url, *, allow_landscape=False):
    """Download once for validation, but point TTS at the ORIGINAL public URL."""
    ensure_public_https(url)
    cache_key = (url, allow_landscape)
    if cache_key in REMOTE_IMAGE_MEMO:
        return REMOTE_IMAGE_MEMO[cache_key]
    # Direct URL validation. No Referer; a browser-only URL is not sufficient.
    # TTS uses its own HTTP client, so this probe remains a preliminary check.
    data = fetch_tts_like_image(url, 12_000_000)
    # DeeDee publishes WebP; wsrv.nl converts it to PNG for TTS.
    is_webp = data[:4] == b'RIFF' and data[8:12] == b'WEBP'
    if not (data.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')) or is_webp):
        raise ValueError('Image server did not return PNG, JPEG or WebP bytes')
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        if im.format not in ('PNG', 'JPEG', 'WEBP'):
            raise ValueError('Unexpected image format: ' + str(im.format))
        width, height = im.size
        if min(width, height) < 200:
            raise ValueError(f'Card image too small: {width}x{height}')
        if not allow_landscape and height <= width * 1.15:
            raise ValueError(f'Expected portrait card art, received {width}x{height}')
        if allow_landscape and not (0.45 < width / height < 2.1):
            raise ValueError(f'Unexpected aspect ratio: {width}x{height}')
    REMOTE_IMAGE_MEMO[cache_key] = (width, height)
    return (width, height)


class OfficialCardImageParser(HTMLParser):
    """Extract image paths, but only from the official cardlist CDN."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in ('img', 'source', 'meta', 'a'):
            return
        for key in ('src', 'data-src', 'data-original', 'data-lazy-src', 'content', 'srcset', 'href'):
            value = attrs.get(key)
            if not value or not isinstance(value, str):
                continue
            # srcset uses a trailing width descriptor after each source.
            for candidate in value.split(','):
                first = candidate.strip().split(' ')[0]
                if '/images/cardlist/' in first and re.search(r'\.(?:png|jpe?g)(?:\?|$)', first, re.I):
                    self.links.append(first)


def official_card_page_images(code: str, *, language: str):
    domain = 'cf-vanguard.com' if language == 'jp' else 'en.cf-vanguard.com'
    page = f'https://{domain}/cardlist/?' + urlencode({'cardno': code})
    try:
        data = fetch(page, 3_500_000, accept='text/html,*/*;q=0.8')
        parser = OfficialCardImageParser()
        parser.feed(data.decode('utf-8', 'replace'))
        urls = [urljoin(page, p) for p in parser.links]
        return [u for u in dict.fromkeys(urls) if urlparse(u).hostname == domain]
    except Exception as exc:
        print(f'    Card page image lookup unavailable for {code}: {type(exc).__name__}', flush=True)
        return []


def jp_image_candidates(code):
    """Resolve Japanese printing numbers to Bushiroad's cardlist CDN paths.

    e.g. DZ-BT01/013 -> .../DZ-BT01/dzbt01_013.png
    Some promos, rarity variants, and special prints use alternate paths,
    so we also inspect the individual official card page on failure.
    """
    code = code.strip().upper()
    match = re.fullmatch(r'([A-Z0-9-]+)/([A-Z0-9-]+)', code)
    if not match:
        raise ValueError(f'Unsupported Japanese card printing: {code}')
    set_code, card_code = match.groups()
    name = set_code.lower().replace('-', '') + '_' + card_code.lower()
    # The official Japanese cardlist CDN normally preserves dashes in folders.
    folders = [set_code, set_code.lower(), set_code.lower().replace('-', '')]
    stems = [name, name.lower()]
    # Some early sets have uppercase rarity suffix in the image filename.
    if card_code[-1:].isalpha():
        stems.append(set_code.lower().replace('-', '') + '_' + card_code[:-1].lower() + card_code[-1:])
    options = [f'{JP_CARD_IMAGE_BASE}{folder}/{stem}.{ext}'
               for folder in folders for stem in stems for ext in ('png', 'jpg')]
    return list(dict.fromkeys(options))


def en_listed_picture(code):
    """The picture file the official card lookup names for this exact printing.

    File names on the official site don't always follow the card number, so ask
    instead of only guessing.
    """
    wanted = str(code or '').strip().upper()
    try:
        url = en_card_api_base(10) + '/card?' + urlencode({'cardno': wanted})
        raw = fetch(url, 2_500_000, accept='application/json', referer=EN_CARDLIST, timeout=10)
        card = json.loads(raw.decode('utf-8-sig')).get('card') or {}
        if str(card.get('card_number') or '').upper() != wanted:
            return []
        picture = str(card.get('picture') or '')
        print(f'    Official card lookup picture for {wanted}: {picture!r}', flush=True)
        path = picture.split('cardlist/')[-1].lstrip('/')
        if ('..' not in path.split('/') and re.fullmatch(r'[A-Za-z0-9_./-]+', path)
                and path.lower().endswith(('.png', '.jpg', '.jpeg'))):
            return ['https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/' + path]
    except Exception as exc:
        print(f'    Picture lookup failed for {wanted}: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
    return []


def resolve_official_en_art(row):
    """Use authentic English card art, even if the upstream source temporarily fails.

    First priority is the official English source selected by Deck Log. A 5xx
    error from Bushiroad's image host can be a transient CDN failure; the
    already-established PNG relay can often fetch the exact same printing.
    Never choose a different card's illustration solely from a similar code.
    """
    code, api_path = row['code'], row.get('img') or ''
    candidates = en_candidate_urls(api_path, code)
    errors = []

    def inspected_url(url, equivalent=False):
        try:
            # The usual direct image check remains first.
            w, h = probe_image_url(url, allow_landscape=True)
            delivered = source_to_public_delivery(url)
            return delivered, w, h, 'original source'
        except Exception as direct_exc:
            errors.append((url, 'direct: ' + str(direct_exc)[:110]))
            if PUBLIC_DELIVERY != 'relay':
                return None
            try:
                # Re-request the identical source through the public PNG
                # delivery relay; the relay may have a healthy cached copy.
                delivered = source_to_public_delivery(url)
                data = fetch_tts_like_image(delivered, limit=15_000_000)
                with Image.open(io.BytesIO(data)) as im:
                    im.load()
                    w, h = im.size
                if min(w, h) < 200 or not (0.45 < w / h < 2.1):
                    raise ValueError(f'Relay returned wrong card dimensions {w}x{h}')
                print('    EN source unavailable; same-printing PNG relay recovered:',
                      code, url, flush=True)
                return delivered, w, h, 'verified relay of source'
            except Exception as relay_exc:
                errors.append((url, 'relay: ' + str(relay_exc)[:110]))
                return None

    def try_urls(urls, equivalent=False):
        for url in urls:
            result = inspected_url(url, equivalent=equivalent)
            if result is None:
                continue
            delivered, w, h, check_mode = result
            if url.endswith(('.png', '.jpg', '.jpeg')):
                delivered, image_label = improved_public_english_face(
                    delivered, w, h, landscape=(w > h))
                print('    Public official EN image:', url, flush=True)
                print('    Delivery:', PUBLIC_DELIVERY, '|', image_label,
                      '| check:', check_mode, flush=True)
                if equivalent:
                    print('    NOTE: explicitly supported equivalent printing.', flush=True)
                return (delivered,
                        'Bushiroad official English artwork; public ' +
                        PUBLIC_DELIVERY + '; ' + image_label,
                        w > h)
        return None

    result = try_urls(candidates)
    if result:
        return result
    result = try_urls(en_listed_picture(code))
    if result:
        return result
    result = try_urls(official_card_page_images(code, language='en'))
    if result:
        return result
    result = try_urls(en_known_equivalent_urls(row), equivalent=True)
    if result:
        return result
    print(f'    No official image found for {code}; {len(errors)} attempts failed. '
          f'Deck list named: {api_path!r}', flush=True)
    for url, problem in errors[-6:]:
        print('      ', url, '--', problem, flush=True)
    raise RuntimeError(
        f'Could not retrieve verified English artwork for {code}; '
        f'checked official source and its public image relay. '
        'No incomplete deck saved.'
    )


# Phase 18.3 TEST ONLY: mild resizing/sharpening for verified JP artwork.
# This is image interpolation, not a replacement for a better original scan.
JP_IMAGE_WIDTH = 960
JP_SHARPEN = 1.0

def improved_public_japanese_face(original_url, original_delivery_url, width, height):
    """Enhance only an identity-verified portrait image, with safe fallback.

    Keep the original card URL intact and only ask the relay to resize/sharpen.
    Never infer card identities from Bushiroad filenames.
    """
    if height <= width or width >= JP_IMAGE_WIDTH or PUBLIC_DELIVERY != 'relay':
        return original_delivery_url, 'Original JP resolution'
    try:
        from urllib.parse import quote
        ensure_public_https(original_url)
        url = ('https://wsrv.nl/?url=' + quote(original_url, safe='')
               + f'&output=png&w={JP_IMAGE_WIDTH}&sharp={JP_SHARPEN}')
        data = fetch_tts_like_image(url, limit=15_000_000)
        if not data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])):
            raise ValueError('Enhancement relay did not return PNG')
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            w, h = im.size
            if w != JP_IMAGE_WIDTH or h <= w:
                raise ValueError(f'Unexpected resized JP image: {w}x{h}')
        print(f'    Japanese readability: {width}x{height} -> {w}x{h}', flush=True)
        return url, f'JP upscale {width}x{height} -> {w}x{h}; mild sharpen'
    except Exception as exc:
        print(f'    JP enhancement unavailable for source: {type(exc).__name__}: {str(exc)[:120]}', flush=True)
        return original_delivery_url, 'Original JP image; enhancement fallback'


def resolve_official_jp_art(code, deedee_image=''):
    """Phase 18.2 development: fail closed on unverified Japanese image identity.

    IMPORTANT: Bushiroad cardlist IMAGE FILENAMES are not guaranteed to equal
    the printed card number. The old jp_image_candidates() heuristic could
    return a valid PNG belonging to a completely different card (notably in
    the DZ-SS21 Ahsha G-zone). An image existing at that guessed URL does NOT
    establish that it is the correct card.

    Until an exact official-page image mapping is implemented and verified,
    use only DeeDee images whose filename encodes the requested printing.
    This is a correctness-first test on the development branch; image-quality
    upgrades are separate. Never substitute unrelated artwork silently.
    """
    code = code.strip().upper()
    candidates = []
    if deedee_image and dee_image_identity(deedee_image) == code:
        candidates.append(deedee_image)

    # Some embedded deck records omit the image URL; DeeDee's canonical
    # artwork path still identifies exactly the printed card, when published.
    if re.fullmatch(r'[A-Z0-9-]+/[A-Z0-9-]+', code):
        group, number = code.lower().split('/', 1)
        canonical = f'https://img.vanguarddeedee-atlas.com/jp/{group}/{number}.webp'
        if dee_image_identity(canonical) == code and canonical not in candidates:
            candidates.append(canonical)

    errors = []
    for url in candidates:
        try:
            w, h = probe_image_url(url, allow_landscape=True)
            delivered = source_to_public_delivery(url)
            delivered, readability = improved_public_japanese_face(url, delivered, w, h)
            print('    Verified exact-printing JP image:', code, url, flush=True)
            kind = ('DeeDee preview picture' if code.startswith(PREVIEW_PREFIX)
                    else 'Exact Japanese card artwork (DeeDee printing ID)')
            return delivered, (kind + '; public ' + PUBLIC_DELIVERY + '; ' + readability), w > h, 'DeeDee exact printing'
        except Exception as exc:
            errors.append(f'{url}: {type(exc).__name__}: {str(exc)[:120]}')

    raise RuntimeError(
        f'No verified exact-printing Japanese image for {code}; '
        'refusing to use guessed Bushiroad filename artwork. '
        'This development-only guard prevents wrong Stride art. '
        'Checked: ' + '; '.join(errors[-3:])
    )

def verify_public_card_back():
    w, h = probe_image_url(PUBLIC_BACK_URL)
    if h <= w:
        raise ValueError('Official card back should be portrait artwork')
    delivered = source_to_public_delivery(PUBLIC_BACK_URL)
    print('Public Bushiroad card back verified; delivery:', PUBLIC_DELIVERY, flush=True)
    return delivered



def validate_card_image(raw: bytes) -> Image.Image:
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        if im.height < 300 or im.height < im.width * 1.15:
            raise ValueError(f'Image is not portrait card art ({im.width}x{im.height})')
        return im.convert('RGB')


def download_en_art(row) -> tuple[Path, str]:
    code = row['code']
    img = row['img']
    target = raw_asset_path('en', code)
    if target.exists():
        return target, 'cached official English art'
    exact = list(dict.fromkeys(en_candidate_urls(img, code) + en_card_page_candidates(code)))
    alternate = en_known_equivalent_urls(row)
    attempted = []
    for url in exact + [u for u in alternate if u not in exact]:
        try:
            raw = fetch(url, 12_000_000)
            image = validate_card_image(raw)
            image.save(target, 'PNG')
            if url in alternate and url not in exact:
                print(f'    NOTE: {code} uses alternate English printing of Energy Generator (DZ-SS09/005EN).', flush=True)
            print('    Verified image:', url, flush=True)
            return target, url
        except Exception as exc:
            attempted.append(f'{url} ({type(exc).__name__})')

    print(f'\nNo verified art for {code} - {row.get("name", "unknown")}.', flush=True)
    print('Exact and equivalent candidates tried:', len(attempted), flush=True)
    print('The card will NOT be silently replaced with unrelated art.', flush=True)
    print('You may paste a direct URL to a card image, or press Enter to stop safely.', flush=True)
    if not INTERACTIVE_MODE:
        raise ValueError(f'Could not find a verified English image for {code}; no incomplete deck saved.')
    manual = input('Optional direct HTTPS image URL: ').strip()
    if manual:
        parsed = urlparse(manual)
        if parsed.scheme != 'https' or parsed.hostname not in ('en.cf-vanguard.com', 'decklog-en.bushiroad.com'):
            raise ValueError('Please supply a direct HTTPS image URL from an official Vanguard site.')
        raw = fetch(manual, 12_000_000)
        image = validate_card_image(raw)
        image.save(target, 'PNG')
        return target, f'manual official image: {manual}'
    raise RuntimeError(f'Official card art missing for {code} (API img={img!r}). '
                       f'Tried {len(attempted)} URLs; no incomplete deck saved.')


def prepare_en_art(row) -> tuple[Path, str]:
    code = row['code']
    target = final_asset_path('en', code)
    if target.exists():
        return target, 'cached enhanced English art'
    raw_path, source = download_en_art(row)
    with Image.open(raw_path) as im:
        final_im, label = enhance_art(im, mode='adaptive')
        final_im.save(target, 'PNG')
    return target, f'{source} | {label}'


# ----------------------------- Japanese source ----------------------------

# DeeDee text export layout varies with Stride and G-zone decks.
# Never discard unrecognized card sections silently.
JP_SECTION_HEADINGS = (
    ('Ride deck', re.compile(r'^(?:ride\s*(?:deck|line|zone)|ライドデッキ)(?:\s*[:：].*)?$', re.I)),
    ('Main deck', re.compile(r'^(?:(?:main\s*)?deck|main\s*deck|メインデッキ)(?:\s*[:：].*)?$', re.I)),
    ('Crests', re.compile(r'^(?:crests?|クレスト)(?:\s*[:：].*)?$', re.I)),
    ('G deck', re.compile(r'^(?:g[ -]?(?:deck|zone)|stride\s*(?:deck|zone)|gユニット|gゾーン|gデッキ)(?:\s*[:：].*)?$', re.I)),
)


def _heading_label(line):
    trimmed = line.strip().strip('【】[]#* ：:')
    trimmed = re.sub(r'\s*\(?(?:\d+\s*(?:cards?|枚))\)?\s*$', '', trimmed, flags=re.I).strip()
    for label, pattern in JP_SECTION_HEADINGS:
        if pattern.fullmatch(trimmed):
            return label
    # A named section with a card-count is likely meaningful, even if not yet known.
    if re.search(r'\bdeck\b|\bzone\b|デッキ|ゾーン', trimmed, re.I) and len(trimmed) < 90:
        return 'UNRECOGNIZED: ' + trimmed
    return None


def parse_export(text):
    result = {'Ride deck': [], 'Main deck': [], 'G deck': [], 'Crests': [], '_unknown': {}, '_unsectioned': [], '_headers': []}
    current = None
    for line_no, original in enumerate(text.splitlines(), 1):
        line = original.strip()
        if not line:
            continue
        heading = _heading_label(line)
        if heading:
            current = heading
            result['_headers'].append((line_no, heading))
            if heading.startswith('UNRECOGNIZED:'):
                result['_unknown'].setdefault(heading, [])
            continue
        match = PATTERN.fullmatch(line)
        if match:
            qty, code, name = match.groups()
            if not (1 <= int(qty) <= 99):
                raise ValueError('Invalid quantity for ' + code)
            item = (int(qty), code.upper(), name)
            if current is None:
                result['_unsectioned'].append(item)
            elif current.startswith('UNRECOGNIZED:'):
                result['_unknown'][current].append(item)
            else:
                result[current].append(item)
    return result


def counts(sections):
    return [sum(qty for qty, _, _ in sections[k]) for k in ('Main deck', 'Ride deck')]


def section_report(sections, source):
    report = {
        'source': source,
        'recognized': {k: {'total': sum(q for q, _, _ in sections[k]), 'cards': sections[k]}
                       for k in ('Main deck', 'Ride deck', 'G deck', 'Crests')},
        'unknown_sections': sections['_unknown'],
        'unsectioned': sections['_unsectioned'],
        'headings': sections['_headers'],
    }
    (ROOT/'phase161_jp_section_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Japanese deck section summary:', flush=True)
    for k in ('Main deck', 'Ride deck', 'G deck', 'Crests'):
        print(f' - {k}: {sum(q for q, _, _ in sections[k])} cards', flush=True)
    for k, v in sections['_unknown'].items():
        print(f' - {k}: {sum(q for q, _, _ in v)} cards (unclassified)', flush=True)
    if sections['_unsectioned']:
        print(f' - Cards outside sections: {len(sections["_unsectioned"])} entries', flush=True)


def classify_unknown_g(sections):
    """Recognized Japanese G-zone cards are already in sections['G deck'].

    No card-count inference and no blocking terminal prompts. A novel label
    must be handled explicitly instead of silently mixing other card types into
    the G zone.
    """
    if sections['_unsectioned']:
        raise ValueError('Some cards appear outside recognized headings. See phase161_jp_section_report.json; no partial deck saved.')
    active = [(key, rows) for key, rows in sections['_unknown'].items() if rows]
    if active:
        labels = ', '.join(f'{heading} ({sum(q for q, _, _ in rows)} cards)' for heading, rows in active)
        raise ValueError(f'Unrecognized Japanese deck sections: {labels}. '
                         'Cannot classify them as G units without a G-zone heading; no partial deck saved.')


def validate_jp_sections(sections):
    main, ride = counts(sections)
    if main != 50 or ride not in (4, 5):
        raise ValueError(f'Expected 50 main + 4 or 5 ride; found {main} main + {ride} ride. See phase161_jp_section_report.json.')
    # No G-zone size cap here: preserve every G card provided by DeeDee.
    if any(sections['_unknown'].values()) or sections['_unsectioned']:
        raise ValueError('Unclassified cards remain; no incomplete deck saved.')


def _deedee_flight_strings(page_html: str):
    """Return decoded Next.js Flight text chunks, not only one fixed script layout."""
    script_re = re.compile(r'self\.__next_f\.push\s*\(\s*(\[.*?\])\s*\)\s*;?\s*</script\s*>', re.S | re.I)
    texts = []
    for match in script_re.finditer(page_html):
        try:
            packet = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(packet, list) and len(packet) > 1 and isinstance(packet[1], str):
            texts.append(packet[1])
    # Also cover embedded initial JSON in pages that no longer use the same Flight layout.
    initial_data = re.search(r'<script[^>]+id=[\'\"]__NEXT_DATA__[\'\"][^>]*>(.*?)</script\s*>', page_html, re.S | re.I)
    if initial_data:
        texts.append(initial_data.group(1))
    return texts


def _find_deedee_candidate_objects(payload: str):
    """Decode complete objects without assuming their first property is 'name'.

    We only search payloads with sections, and try object starts; JSONDecoder
    verifies the complete JSON object, so arbitrary string slices cannot pass.
    """
    if 'sections' not in payload and 'rideDeck' not in payload:
        return
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{', payload):
        try:
            candidate, end = decoder.raw_decode(payload, match.start())
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(candidate, dict):
            if ('sections' in candidate and isinstance(candidate['sections'], (list, dict))) or (
                'mainDeck' in candidate and 'rideDeck' in candidate
            ):
                yield candidate


# DeeDee uses display variants such as d-pr/1687_1st.webp for cards whose
# official printing number remains D-PR/1687. Preserve the source URL while
# stripping ONLY a recognized alternate-art marker from the printing number.
PREVIEW_PREFIX = 'DZ-NEW/'  # cards DeeDee shows before they have a number


def dee_image_identity(image):
    if not isinstance(image, str) or not image:
        return None
    parsed = urlparse(image)
    if parsed.scheme != 'https' or parsed.hostname != 'img.vanguarddeedee-atlas.com':
        return None
    # A card that isn't released yet has no number in its picture address.
    # Give it a stand-in number so it doesn't stop the whole deck.
    preview = re.fullmatch(r'/upcoming/(?:[A-Za-z0-9_-]+/)*([A-Za-z0-9-]+)\.(?:webp|png|jpe?g)',
                           parsed.path, re.I)
    if preview:
        return (PREVIEW_PREFIX + preview.group(1)).upper()
    match = re.fullmatch(r'/jp/([A-Za-z0-9-]+)/([A-Za-z0-9_-]+)\.(?:webp|png|jpe?g)', parsed.path, re.I)
    if not match:
        return None
    group, filename = match.groups()
    # Exact known edition/illustration suffixes; leave actual printing identifiers
    # (FFR16, 018EN-R, etc.) untouched. Never turn unknown suffixes into IDs.
    edition = re.fullmatch(r'([A-Za-z0-9-]+)_([1-9][0-9]*(?:st|nd|rd|th))', filename, re.I)
    if edition:
        filename = edition.group(1)
    elif '_' in filename:
        return None
    return (group + '/' + filename).upper()


def dee_card_image(card):
    if not isinstance(card, dict):
        return ''
    source = card.get('card') if isinstance(card.get('card'), dict) else {}
    for record in (card, source):
        for key in ('image', 'imageUrl', 'img', 'image_url', 'src'):
            image = record.get(key)
            if isinstance(image, dict):
                image = image.get('url') or image.get('src')
            if isinstance(image, str) and dee_image_identity(image):
                return image
    return ''


def _parse_deedee_card(card: dict, section_name: str):
    if not isinstance(card, dict):
        raise ValueError(f'Invalid card entry under {section_name}.')
    qty = card.get('quantity', card.get('qty', card.get('count', card.get('num'))))
    if isinstance(qty, str) and qty.isdigit():
        qty = int(qty)
    if type(qty) is not int or not (1 <= qty <= 99):
        raise ValueError(f'Invalid or missing card quantity in {section_name}: {str(card)[:140]}')

    raw_img = card.get('image') or card.get('imageUrl') or card.get('img') or ''
    if isinstance(raw_img, dict):
        raw_img = raw_img.get('url') or raw_img.get('src') or ''
    image = str(raw_img)
    image_identity = dee_image_identity(image)
    if image_identity:
        code = image_identity
    elif isinstance(card.get('cardNumber') or card.get('card_number') or card.get('code'), str):
        # Some variants expose card number directly, even without a full image URL.
        code = str(card.get('cardNumber') or card.get('card_number') or card.get('code')).upper()
        if not re.fullmatch(r'[A-Z0-9-]+/[A-Z0-9-]+', code):
            raise ValueError('Unsupported card number: ' + code)
    else:
        raise ValueError(f'Cannot locate Japanese printing in {section_name}: {image[:180]}')
    return qty, code, str(card.get('name') or card.get('cardName') or code)


def _sections_from_deedee_object(obj: dict):
    """Convert verified DeeDee structured JSON to the shared importer section model."""
    section_names = {
        'ride deck': 'Ride deck', 'ride': 'Ride deck', 'ridedeck': 'Ride deck',
        'main deck': 'Main deck', 'main': 'Main deck', 'maindeck': 'Main deck',
        'g deck': 'G deck', 'g zone': 'G deck', 'gdeck': 'G deck', 'stride deck': 'G deck',
        'crests': 'Crests', 'crest': 'Crests',
    }
    result = {'Ride deck': [], 'Main deck': [], 'G deck': [], 'Crests': [],
              '_unknown': {}, '_unsectioned': [], '_headers': [], '_image_sources': {}}
    groups = obj.get('sections')
    if isinstance(groups, dict):
        groups = [{'title': key, 'cards': value} for key, value in groups.items()]
    elif not isinstance(groups, list):
        groups = [{'title': key, 'cards': obj.get(key, [])} for key in ('mainDeck', 'rideDeck', 'gDeck', 'crests') if key in obj]
    if not groups:
        raise ValueError('No section records.')
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError('Invalid DeeDee deck section.')
        title = str(group.get('title') or group.get('name') or group.get('type') or
                    group.get('section') or group.get('label') or '').strip()
        label = section_names.get(re.sub(r'\s+', ' ', title).lower())
        cards = group.get('cards', group.get('items', group.get('entries', [])))
        if isinstance(cards, dict):
            cards = list(cards.values())
        if not isinstance(cards, list):
            raise ValueError('Invalid list of cards for section ' + title)
        if label is None:
            if cards:
                raise ValueError('Unrecognized nonempty section: ' + title)
            continue
        for card in cards:
            qty, code, name = _parse_deedee_card(card, label)
            result[label].append((qty, code, name))
            image = dee_card_image(card)
            if image and dee_image_identity(image) == code:
                result['_image_sources'].setdefault(code, image)
    validate_jp_sections(result)
    return result


def extract_deedee_page_sections(page_html: str, deck_path: str):
    """Read complete DeeDee deck from the Next.js server page state.

    Previously required object to start with {"name": and sharePath to be exact.
    New decks may serialize props in a different order or omit that property.
    Instead require a valid 50-card main deck and 4/5-card ride deck, and
    deduplicate equivalent embedded copies. Never save a partial deck.
    """
    chunks = _deedee_flight_strings(page_html)
    combined = ''.join(chunks)
    # Prefer direct page props, then the joined stream for split Flight packets.
    payloads = chunks + ([combined] if len(chunks) > 1 else [])
    valid = []
    rejected = []
    seen = set()
    deck_id = deck_path.rstrip('/').split('/')[-1].lower()
    for payload in payloads:
        if 'sections' not in payload and 'rideDeck' not in payload:
            continue
        for obj in _find_deedee_candidate_objects(payload):
            try:
                sections = _sections_from_deedee_object(obj)
            except ValueError as exc:
                if len(rejected) < 12:
                    rejected.append(str(exc))
                continue
            share = str(obj.get('sharePath') or obj.get('share_path') or obj.get('url') or '').lower()
            obj_id = str(obj.get('id') or obj.get('deckId') or obj.get('deck_id') or '').lower()
            matches_id = deck_id in share or deck_id == obj_id
            signature = json.dumps(sections, sort_keys=True, ensure_ascii=True)
            if signature not in seen:
                seen.add(signature)
                valid.append((sections, matches_id, str(obj.get('name') or obj.get('title') or '')))

    # If the server did not provide deck ID inside the object, accepting a
    # single structurally valid deck from this exact public page is safe.
    matched = [entry for entry in valid if entry[1]]
    options = matched if matched else valid
    diagnostics = {
        'deck_url_path': deck_path,
        'next_flight_chunks': len(chunks),
        'structurally_valid_distinct_decks': len(valid),
        'matching_deck_ids': len(matched),
        'sample_rejection_reasons': rejected,
    }
    (ROOT / 'phase162_url_parser_report.json').write_text(
        json.dumps(diagnostics, indent=2, ensure_ascii=False), encoding='utf-8')
    print('DeeDee URL parser: ', diagnostics['next_flight_chunks'], 'page-data chunks;',
          diagnostics['structurally_valid_distinct_decks'], 'valid deck structures.', flush=True)
    if len(options) != 1:
        for reason in rejected:
            print('[DeeDee diag] strict parser rejected:', reason[:300], flush=True)
        raise ValueError(f'Could not uniquely identify a complete public DeeDee deck ('
                         f'found {len(options)} candidates). See phase162_url_parser_report.json. '
                         'No incomplete deck was generated.')
    selected = options[0][0]
    print('Validated public DeeDee deck sections successfully.', flush=True)
    return selected


def _phase161_find_embedded_objects(source_html):
    """Look for complete deck candidates in varying Next.js HTML structures.

    Only fully decoded JSON with validated 50 main + 4/5 ride is accepted.
    No scraping guessed counts from rendered text; no missing cards silently omitted.
    """
    documents = []
    chunks = _deedee_flight_strings(source_html)
    documents.extend(chunks)
    if chunks:
        documents.append(''.join(chunks))
    # Some newer DeeDee pages put the data in other script tags, or nested
    # JSON strings rather than the familiar self.__next_f.push packet.
    for match in re.finditer(r'<script\b[^>]*>(.*?)</script\s*>', source_html, re.I|re.S):
        val = match.group(1)
        if any(key in val for key in ('sections', 'rideDeck', 'ride_deck', 'mainDeck')):
            documents.append(val)
    if not documents:
        documents = [source_html]

    decoder = json.JSONDecoder()
    candidates = []
    visited = set()
    variants = []
    for document in documents:
        variants.append(document)
        variants.append(unescape(document))
        # A second level of backslash escaping occurs in some serialized flight
        # records. Unescape once without modifying ordinary JSON unnecessarily.
        if '\\"' in document and len(document) <= 3_500_000:
            variants.append(document.replace('\\"','"'))
    # Distinguish variants by content but cap the amount to avoid huge sites.
    for data in variants:
        if not any(k in data for k in ('sections', 'rideDeck', 'ride_deck', 'mainDeck')):
            continue
        # JSON objects can appear partway through a Flight stream.
        starts = list(re.finditer(r'\{', data))
        if len(starts) > 30000:
            starts = starts[:30000]
        for loc in starts:
            try:
                obj, _end = decoder.raw_decode(data, loc.start())
            except (ValueError, TypeError):
                continue
            if not isinstance(obj, dict):
                continue
            # A direct sections object or a wrapper with mainDeck + rideDeck.
            if not ('sections' in obj or ('mainDeck' in obj and 'rideDeck' in obj)):
                continue
            marker = json.dumps(obj, ensure_ascii=True, sort_keys=True, default=str)
            if marker in visited:
                continue
            visited.add(marker)
            candidates.append(obj)
    return candidates, len(chunks)


def _phase161_parse_card(row, section_name):
    """Accept both flat and nested public DeeDee card records."""
    if not isinstance(row, dict):
        raise ValueError(f'{section_name}: card record was not an object')
    nest = row.get('card') if isinstance(row.get('card'),dict) else {}
    quantity = next((v for v in (row.get('quantity'),row.get('qty'),row.get('count'),row.get('num'),nest.get('quantity')) if v is not None), None)
    if isinstance(quantity, str) and quantity.isdigit():
        quantity=int(quantity)
    if type(quantity) is not int or not 1 <= quantity <= 99:
        raise ValueError(f'{section_name}: missing card quantity in {str(row)[:170]}')
    candidates=[]
    for ob in (row,nest):
        for key in ('card_number','cardNumber','code','number','cardNo','card_no','printing'):
            v=ob.get(key)
            if isinstance(v,str):
                candidates.append(v.strip())
        for key in ('image','imageUrl','img','image_url','src'):
            v=ob.get(key)
            if isinstance(v,dict):
                v=v.get('url') or v.get('src') or ''
            if isinstance(v,str):
                candidates.append(v.strip())
    code=None
    for value in candidates:
        image_code = dee_image_identity(value)
        if image_code:
            code = image_code
            break
        if re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9-]+', value):
            code=value.upper()
            break
    if not code:
        raise ValueError(f'{section_name}: no printing ID in {str(row)[:170]}')
    name=next((ob.get('name') or ob.get('cardName') or ob.get('card_name') for ob in (nest,row) if ob.get('name') or ob.get('cardName') or ob.get('card_name')),None)
    return int(quantity),code,str(name or code)


def _phase161_candidate_sections(obj):
    out={'Ride deck':[],'Main deck':[],'G deck':[],'Crests':[], '_unknown':{},'_unsectioned':[],'_headers':[], '_image_sources': {}}
    groups=obj.get('sections')
    if isinstance(groups,dict):
        groups=[{'title': k, 'cards':v} for k,v in groups.items()]
    elif not isinstance(groups,list):
        aliases={'mainDeck':'Main deck','main_deck':'Main deck','rideDeck':'Ride deck','ride_deck':'Ride deck','gDeck':'G deck','g_deck':'G deck','crests':'Crests','crest':'Crests'}
        groups=[{'title': alias,'cards':obj[k]} for k,alias in aliases.items() if k in obj]
    if not isinstance(groups,list) or not groups:
        raise ValueError('Deck has no recognizable sections')
    alias={'ride deck':'Ride deck','ride':'Ride deck','ridedeck':'Ride deck','ride cards':'Ride deck',
           'main deck':'Main deck','main':'Main deck','maindeck':'Main deck','main cards':'Main deck',
           'g deck':'G deck','g zone':'G deck','gdeck':'G deck','stride deck':'G deck','strides':'G deck',
           'crests':'Crests','crest':'Crests','ride deck crest':'Crests'}
    for group in groups:
        if not isinstance(group,dict):
            raise ValueError('Section record is not an object')
        title = str(group.get('title') or group.get('label') or group.get('section') or group.get('type') or group.get('name') or '')
        label=alias.get(re.sub(r'[\s_-]+',' ',title.strip().lower()))
        cards=next((group[k] for k in ('cards','entries','items','cardList','card_list') if isinstance(group.get(k),(dict,list))),[])
        if isinstance(cards,dict):
            cards=list(cards.values())
        if label is None:
            if cards:
                raise ValueError(f'Unrecognized nonempty section "{title}" ({len(cards)} records)')
            continue
        for row in cards:
            qty, code, name = _phase161_parse_card(row,label)
            out[label].append((qty, code, name))
            image = dee_card_image(row)
            if image and dee_image_identity(image) == code:
                out['_image_sources'].setdefault(code, image)
    validate_jp_sections(out)
    return out


def _phase161_extract_sections(page_html, deck_path):
    """Try the proven parser first, then tolerate newer DeeDee card layouts."""
    # Try our established, stricter parser. If that succeeds, use its result.
    try:
        return _phase161_original_extract(page_html,deck_path)
    except ValueError as prior:
        previous_error=str(prior)
    candidates, chunk_count=_phase161_find_embedded_objects(page_html)
    deck_id=deck_path.rstrip('/').split('/')[-1].lower()
    valid=[]; errors=[]; fingerprints=set()
    for candidate in candidates:
        try:
            sections=_phase161_candidate_sections(candidate)
        except (ValueError,TypeError,KeyError) as exc:
            if len(errors)<25: errors.append(str(exc)[:350])
            continue
        signature=json.dumps(sections,sort_keys=True)
        if signature in fingerprints: continue
        fingerprints.add(signature)
        share=str(candidate.get('sharePath') or candidate.get('share_path') or candidate.get('url') or '').lower()
        ident=str(candidate.get('id') or candidate.get('deckId') or candidate.get('deck_id') or '').lower()
        matched=deck_id in share or deck_id == ident
        valid.append((sections,matched))
    exact=[x for x in valid if x[1]]
    choices=exact if exact else valid
    report={'deck_url_path':deck_path,'flight_chunks':chunk_count,'candidate_objects':len(candidates),
            'valid_decks':len(valid),'matching_id_decks':len(exact),'prior_parser_error':previous_error,
            'sample_rejections':errors}
    (ROOT/'phase162_url_parser_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    if len(choices)!=1:
        print('[DeeDee diag] chunks:', chunk_count, '| candidate objects:', len(candidates),
              '| valid decks:', len(valid), flush=True)
        for reason in errors[:12]:
            print('[DeeDee diag] fallback parser rejected:', reason[:300], flush=True)
        joined=''.join(_deedee_flight_strings(page_html))
        for marker in ('"sections"','"rideDeck"','"mainDeck"','"gDeck"','"crests"','"cards"'):
            at=joined.find(marker)
            print('[DeeDee diag]', marker, 'count', joined.count(marker),
                  '|', repr(joined[at:at+250]) if at>=0 else '-', flush=True)
        raise ValueError(f'Automatic DeeDee URL import found {len(choices)} valid decks. ' 
                         'For diagnosis, send phase162_failed_deedee_page.html and phase162_url_parser_report.json. ' 
                         'No incomplete deck saved.')
    print('DeeDee fallback parser recognized a complete deck.', flush=True)
    return choices[0][0]


_phase161_original_extract=extract_deedee_page_sections
extract_deedee_page_sections=_phase161_extract_sections


def try_read_dd_url(url):
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.netloc.lower() not in ('www.vanguarddeedee-atlas.com','vanguarddeedee-atlas.com') or not re.fullmatch(r'/decks/[0-9a-fA-F-]{36}/?',parsed.path):
        raise ValueError('Please use a public DeeDee URL.')
    original = fetch(url, 3_500_000, accept='text/html,*/*;q=0.8').decode('utf-8','replace')
    # Keep exact diagnostics for genuinely new DeeDee layouts without requiring
    # the user to re-open DevTools. The file is saved only when validation fails.
    try:
        sections = extract_deedee_page_sections(original, parsed.path.rstrip('/'))
    except Exception:
        (ROOT / 'phase162_failed_deedee_page.html').write_text(original, encoding='utf-8')
        print('Saved page diagnostic: phase162_failed_deedee_page.html', flush=True)
        raise
    section_report(sections, 'public DeeDee embedded structured deck data')
    return sections


def text_fallback():
    print('\nFALLBACK: Open the DeeDee deck and choose Export as text.',flush=True)
    print('Save ALL sections, including the G deck, into dee_deck_export.txt in this folder.',flush=True)
    if not INTERACTIVE_MODE:
        raise ValueError('DeeDee URL parsing failed and an interactive text-export fallback is unavailable in TTS.')
    input('Press Enter once the text file is saved: ')
    p=ROOT/'dee_deck_export.txt'
    if not p.exists():
        raise FileNotFoundError('Missing '+str(p))
    sections=parse_export(p.read_text(encoding='utf-8-sig'))
    section_report(sections,'DeeDee text export')
    return sections



def validate_translation(text):
    """Allow actual English ability prose; reject embedded website/deck JSON.

    Restored in 14.4.1: 14.4 called this function without defining it,
    causing ALL DeeDee translation attempts to fail silently.
    """
    text = re.sub(r'[ \t]+', ' ', text).strip()
    if len(text) < 12:
        return None, 'too short / empty'
    if len(text) > TRANSLATION_MAX:
        return None, 'exceeds safe ability length'
    low = text.lower()
    bad_tokens = (
        'groupname', 'sharepath', 'deckname', 'landscape', 'quantity',
        'null,', 'null}', '"image"', '"cards"', '"sections"',
        'img.vanguarddeedee', 'next_flight', '__next_data__',
        'application/json', 'https://', 'http://', '.webp', '.png',
        '"name":', '"title":',
    )
    if any(tok in low for tok in bad_tokens):
        return None, 'contains site/deck metadata'
    if any(ch in text for ch in ('{', '}')):
        return None, 'structured data syntax'
    if text.count('"') > 12:
        return None, 'excessive quotes'
    if len(re.findall(r'[A-Za-z]{3,}', text)) < 3:
        return None, 'insufficient English prose'
    return text, None

def dd_translation(code):
    url = 'https://www.vanguarddeedee-atlas.com/cards/' + code
    try:
        parser = TranslationParser()
        parser.feed(fetch(url, 2_500_000, accept='text/html,*/*;q=0.8').decode('utf-8', 'replace'))
        raw = ' '.join(parser.parts)
        raw = re.sub(r'[ \t]+', ' ', raw)
        raw = re.sub(r'\s*\n\s*', '\n', raw).strip()
        value, reason = validate_translation(raw)
        if reason:
            print(f'    Translation rejected for {code}: {reason}', flush=True)
        return value
    except Exception as exc:
        print(f'    Translation retrieval failed for {code}: {type(exc).__name__}', flush=True)
        return None



# --------------------- Official English ability fallback ---------------------

def english_printing_candidates(japanese_code: str):
    """Only exact set-number counterparts; no arbitrary name-matching printings.

    The official English card number places EN before any '-R' rarity suffix.
    E.g. DZ-SS02/001 => DZ-SS02/001EN
         DZ-SS02/001-R => DZ-SS02/001EN-R
    """
    code = japanese_code.strip().upper()
    if not re.fullmatch(r'[A-Z0-9-]+/[A-Z0-9-]+', code):
        return []
    if code.endswith('EN') or re.search(r'EN-[A-Z0-9]+$', code):
        return [code]
    head, tail = code.split('/', 1)
    # Japanese special-rarity suffixes are not guaranteed to exist in English.
    variants = []
    if re.search(r'-(?:R|RR|RRR|SR|FR|FFR|SP)$', tail):
        base, suffix = tail.rsplit('-', 1)
        variants.extend([f'{head}/{base}EN-{suffix}', f'{head}/{base}EN'])
    else:
        variants.append(f'{code}EN')
    return list(dict.fromkeys(variants))


EN_CARDLIST = 'https://en.cf-vanguard.com/cardlist/'
EN_API_BASE = []


def en_card_api_base(timeout=25) -> str:
    """The card page is filled in by script; read the lookup address it uses."""
    if not EN_API_BASE:
        page = fetch(EN_CARDLIST, 2_500_000, accept='text/html,*/*;q=0.8', timeout=timeout).decode('utf-8', 'replace')
        hit = re.search(r'["\']?apiBase["\']?\s*:\s*["\']([^"\']+)["\']', page)
        if not hit:
            raise ValueError('official card lookup address not found')
        base = urljoin(EN_CARDLIST, hit.group(1).replace('\\/', '/')).rstrip('/')
        if urlparse(base).scheme != 'https' or urlparse(base).hostname != 'en.cf-vanguard.com':
            raise ValueError('official card lookup address is not on the official site')
        print(f'    Official English card lookup: {base}', flush=True)
        EN_API_BASE.append(base)
    return EN_API_BASE[0]


# Only real web tags. Card text writes group names as <SEES> or <Ally>, which must stay.
HTML_TAG = re.compile(r'(?i)</?(?:br|p|div|span|a|b|i|u|s|em|strong|small|big|img|font|ul|ol|li|sup|sub|'
                      r'table|thead|tbody|tr|td|th|ruby|rb|rt|rp|h[1-6]|hr|wbr|center)(?=[\s/>])[^>]*>')


def clean_card_text(value: str) -> str:
    text = str(value or '')
    text = re.sub(r'(?i)<br\s*/?>', '\n', text)
    text = re.sub(r'(?i)<img[^>]*\balt=["\']([^"\']*)["\'][^>]*>', r'[\1]', text)
    text = HTML_TAG.sub('', text)
    text = html.unescape(text).replace('\xa0', ' ').replace('\r', '')
    text = text.replace('【', '[').replace('】', ']')
    text = re.sub(r'[ \t]+', ' ', text)
    return re.sub(r'\n\s*\n+', '\n', text).strip()


def same_number_in_english(code):
    """Booster sets share card numbers between Japanese and English. Others may not.

    Japanese DZ-SS11/005 is Pense; DZ-SS11/005EN is Anachronous Dragon.
    Lettered numbers of booster sets differ too: Japanese DZ-BT11/EX21 is Frieren (grade 0)
    and EX21EN is Shelley Rolen (grade 1); DZ-BT09/SR26 is grade 1 and SR26EN grade 2.
    Only plain numbers count.
    """
    return bool(re.match(r'(?:D|DZ|V)-(?:BT|LBT|TB|TBP)\d+/\d+$', str(code).strip().upper()))


def official_english_translation(jp_code: str, timeout=25):
    """English text of the same card number from Bushiroad's card lookup.

    The answer must carry the exact number that was asked for, otherwise it is
    ignored: never attach another card's text.
    """
    code = jp_code.strip().upper()
    # For a Japanese number that may belong to another card in English, a match proves nothing.
    if not re.search(r'EN(?:-[A-Z0-9]+)?$', code) and not same_number_in_english(code):
        return None, None
    for wanted in english_printing_candidates(code):
        try:
            url = en_card_api_base(timeout) + '/card?' + urlencode({'cardno': wanted})
            raw = fetch(url, 2_500_000, accept='application/json', referer=EN_CARDLIST, timeout=timeout)
            card = json.loads(raw.decode('utf-8-sig')).get('card') or {}
            if str(card.get('card_number') or '').upper() != wanted:
                print(f'    Official English {wanted}: no exact match', flush=True)
                continue
            grade = re.search(r'[0-5]', str(card.get('grade') or ''))
            listed = vgtop_text.DECK_GRADES.get(code)
            if grade and listed is not None and int(grade.group()) != listed:
                print(f'    Official English {wanted}: grade {grade.group()}, but Deck Log lists {listed}. '
                      'Another card, not used.', flush=True)
                continue
            if grade:
                vgtop_text.GRADES[code] = int(grade.group())
            text = clean_card_text(card.get('text'))
            if text in ('', '-') or len(text) > 3000:
                print(f'    Official English {wanted}: no usable ability text', flush=True)
                continue
            print(f'    Official English text found: {wanted}', flush=True)
            return text, EN_CARDLIST + '?' + urlencode({'cardno': wanted})
        except Exception as exc:
            print(f'    Official English lookup {wanted} failed: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
    return None, None


def download_jp_art(code: str, source_url: str = '') -> tuple[Path, str]:
    target = raw_asset_path('jp', code)
    if target.exists():
        return target, 'cached JP art'

    group, number = code.lower().split('/', 1)
    for backup in (ROOT / 'phase4_images' / f'{group}_{number}.png', ROOT / 'phase3_images' / f'{group}_{number}.png'):
        if backup.exists():
            shutil.copy2(backup, target)
            return target, f'cached backup {backup.name}'

    canonical = f'https://img.vanguarddeedee-atlas.com/jp/{group}/{number}.webp'
    sources = []
    if source_url and dee_image_identity(source_url) == code.upper():
        sources.append(source_url)
    if canonical not in sources:
        sources.append(canonical)
    errors = []
    for image_url in sources:
        try:
            raw = fetch(image_url, 8_000_000)
            with Image.open(io.BytesIO(raw)) as im:
                im.load()
                if min(im.size) < 180:
                    raise ValueError(f'Artwork too small: {im.size}')
                im.convert('RGB').save(target, 'PNG')
            return target, image_url
        except Exception as exc:
            errors.append(f'{image_url}: {type(exc).__name__}: {str(exc)[:90]}')
    raise RuntimeError(f'Japanese artwork for {code} could not be downloaded. ' + '; '.join(errors))


def prepare_jp_art(code: str, source_url: str = '') -> tuple[Path, str]:
    target = final_asset_path('jp', code)
    if target.exists():
        return target, 'cached enhanced JP art'
    raw_path, source = download_jp_art(code, source_url)
    with Image.open(raw_path) as im:
        final_im, label = enhance_art(im, mode='adaptive')
        final_im.save(target, 'PNG')
    return target, f'{source} | {label}'


# ------------------------------- TTS output -------------------------------

def asset_url(value):
    # Saved objects must never contain localhost links or local file paths.
    if not isinstance(value, str):
        raise TypeError('Phase 16.5 requires online artwork URLs')
    return ensure_deliverable_url(value)


def tform_landscape(is_landscape):
    tr = tform()
    if is_landscape:
        tr['rotY'] = 90.0
    return tr


def original_is_landscape(lang, code):
    path = raw_asset_path(lang, code)
    try:
        with Image.open(path) as im:
            return im.width > im.height
    except (OSError, FileNotFoundError):
        return False


def build_tts_output(title: str, description: str, main_rows: list, ride_rows: list, unique_order: list, card_info: dict, g_rows=None, crest_rows=None):
    back = verify_public_card_back()

    keys = {code: i + 1 for i, code in enumerate(unique_order)}
    custom = {
        str(keys[code]): {
            'FaceURL': asset_url(card_info[code]['face']),
            'BackURL': asset_url(back),
            'NumWidth': 1,
            'NumHeight': 1,
            'BackIsHidden': True,
            'UniqueBack': False,
            'Type': 0,
        }
        for code in unique_order
    }

    def card(row):
        code = row['code']
        card_id = keys[code]
        return {
            'Name': 'Card',
            'Transform': tform_landscape(card_info[code].get('landscape', False)),
            'Nickname': row['name'],
            'Description': card_info[code]['description'],
            'CardID': card_id * 100,
            # Hand and Alt-zoom show sideways cards the right way round.
            'SidewaysCard': card_info[code].get('landscape', False),
            'GUID': guid(),
            'CustomDeck': {str(card_id): custom[str(card_id)]},
        }

    def pile(rows, label, x):
        cards = [card(r) for r in rows for _ in range(r['qty'])]
        return {
            'Name': 'DeckCustom',
            'Transform': tform(x),
            'Nickname': label,
            'Description': description + '\n\n[VG_TOP_CARD]\nTop-card tooltip reader will activate after loading.',
            'DeckIDs': [c['CardID'] for c in cards],
            'CustomDeck': custom,
            'ContainedObjects': cards,
            'GUID': guid(),
            'SidewaysCard': False,
        }

    states = [pile(main_rows, f'{title} - Main deck', -3), pile(ride_rows, f'{title} - Ride deck', 3)]
    if g_rows:
        g_count = sum(row['qty'] for row in g_rows)
        if g_count == 1:
            # A single card must be a Card, not a one-card DeckCustom pile.
            solo = card(next(r for r in g_rows if r['qty']))
            solo['Transform']['posX'] = 7.0
            solo['Nickname'] += ' - G zone'
            states.append(solo)
        else:
            states.append(pile(g_rows, f'{title} - G deck', 7))
    for i, crest in enumerate(crest_rows or []):
        obj = card(crest)
        obj['Transform'] = tform(10 + i * 2)
        if card_info[crest['code']].get('landscape', False):
            obj['Transform']['rotY'] = 90.0
        obj['Nickname'] += ' - Crest'
        states.append(obj)

    # A small persistent Lua helper updates the visible top card tooltip when
    # players ride or stride. This avoids requiring a destructive Global script
    # modification to the user's existing Vanguard table mod.
    helper_script = (ROOT / 'VG_STACK_TOOLTIP.lua').read_text(encoding='utf-8')
    helper = {
        'Name': 'BlockSquare',
        'Transform': {
            'posX': 11.0, 'posY': 1.1, 'posZ': -6.0,
            'rotX': 0.0, 'rotY': 0.0, 'rotZ': 0.0,
            'scaleX': 0.28, 'scaleY': 0.28, 'scaleZ': 0.28,
        },
        'Nickname': 'VG Stack Tooltip Reader - KEEP ON TABLE',
        'Description': 'Automatically shows English abilities of the top card of a face-up Vanguard stack. Do not delete while playing.',
        'ColorDiffuse': {'r': 0.15, 'g': 0.55, 'b': 0.95},
        'LuaScript': helper_script,
        'LuaScriptState': '',
        'GUID': guid(),
    }
    states.append(helper)
    obj = {
        'SaveName': title,
        'GameMode': '', 'Date': '', 'Table': '', 'Sky': '', 'Note': '', 'Rules': '', 'PlayerTurn': '',
        'ObjectStates': states,
    }
    return obj


def run_server():
    print(f'Local image server: {HOST}', flush=True)
    print('KEEP THIS WINDOW OPEN while testing in TTS. Ctrl+C stops the local image server.', flush=True)
    server = ThreadingHTTPServer(('127.0.0.1', PORT), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
    server.serve_forever()




LINK_REPORT = []

def write_link_report():
    if not LINK_REPORT:
        return
    file = ROOT / 'phase165_public_image_report.json'
    file.write_text(json.dumps({
        'note': 'Bushiroad-original links (optionally relayed as PNG) passed preliminary image checks, not live TTS testing.',
        'delivery': PUBLIC_DELIVERY,
        'card_links': LINK_REPORT,
        'local_links_in_saved_object': 0,
        'live_multiplayer_verified': False,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Verified public links saved in:', file.name, flush=True)
    print('IMPORTANT: Real TTS multiplayer access NOT yet verified.', flush=True)
    print('If TTS prints unsupported format UNKNOWN, send the URL in red.', flush=True)

# ------------------------------ import flows ------------------------------

ART_WORKERS = 5  # card pictures prepared at the same time


def with_one_retry(fn, *args):
    """Several downloads at once can hit a brief refusal; try once more."""
    try:
        return fn(*args)
    except Exception:
        time.sleep(2)
        return fn(*args)


def name_card(row, exc):
    """Stand-in for a missing picture, so one card never blocks a deck.

    First another printing of the same card; failing that, a card with name and number.
    """
    import regular_art
    import vgtop_missing_art
    print(f'    Artwork unavailable for {row["code"]} : {type(exc).__name__}', flush=True)
    other = regular_art.find(sys.modules[__name__], row['code'], row.get('name'), row.get('lang') or 'en')
    if other:
        return other
    name = str(row.get('name') or '').strip()
    # The stand-in picture's font has no Japanese letters.
    if not name or re.search('[\u3040-\u30ff\u3400-\u9fff]', name):
        name = 'Hover for card details'
    return (vgtop_missing_art.make_url(row['code'], name[:200]),
            'ART UNAVAILABLE: name card shown instead', False)


def energy_generator_text(name):
    """Backup text for a promo Energy Generator: every printing has the same rules."""
    if str(name or '').strip().lower() != 'energy generator':
        return None, ''
    text, _ = official_english_translation('DZ-SS09/005EN', timeout=8)
    if text:
        return text, 'ENGLISH ABILITIES (Bushiroad, same card as DZ-SS09/005EN):'
    text, _ = vgtop_text.page_text(sys.modules[__name__], 'energy-generator')
    if text:
        return text, 'ENGLISH ABILITIES (VGTopDecks, unofficial, matched by name):'
    return None, ''


def run_english(user_value: str):
    code = en_code_from_input(user_value)
    if urlparse(user_value.strip()).hostname == JP_SITE_HOST:
        return run_decklog_ja(code, jp_site=True)
    deck = get_en_deck(code)
    if not deck.get('list'):
        # Deck Log keeps its Japanese-language (/ja/) decks behind a second address.
        return run_decklog_ja(code)
    main_deck, ride_deck, chosen = choose_en_zones(deck)
    g_rows = detect_en_gdeck(deck, chosen)
    print(f'Validated English deck: 50 main + {sum(x["qty"] for x in ride_deck)} ride + {sum(x["qty"] for x in g_rows)} G (from {chosen}).', flush=True)

    unique_order = []
    seen = set()
    for row in main_deck + ride_deck + g_rows:
        if row['code'] not in seen:
            seen.add(row['code'])
            unique_order.append(row['code'])

    # Fetch official EN ability descriptions in parallel while we resolve artwork.
    # A slow/missing official card page should not stall an entire deck for minutes.
    from concurrent.futures import ThreadPoolExecutor
    ability_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='vg-english-rules')
    ability_futures = {
        c: ability_pool.submit(official_english_translation, c, timeout=8)
        for c in unique_order
    }
    def english_art(row):
        face, quality, landscape = resolve_official_en_art(row)
        return normalized_landscape_face(face, landscape), quality, landscape

    art_pool = ThreadPoolExecutor(max_workers=ART_WORKERS, thread_name_prefix='vg-en-art')
    art_futures = {
        c: art_pool.submit(with_one_retry, english_art,
                           next(r for r in main_deck + ride_deck + g_rows if r['code'] == c))
        for c in unique_order
    }
    card_info = {}
    for i, code_key in enumerate(unique_order, 1):
        row = next(r for r in main_deck + ride_deck + g_rows if r['code'] == code_key)
        print(f'[{i}/{len(unique_order)}] EN {row["code"]}', flush=True)
        try:
            face, quality, landscape = art_futures[code_key].result()
        except Exception as exc:
            face, quality, landscape = name_card(row, exc)
        if landscape:
            quality += ' | landscape normalized to portrait card mesh'
        LINK_REPORT.append({'lang': 'en', 'code': row['code'], 'source': 'Bushiroad EN', 'url': face, 'mode': PUBLIC_DELIVERY})
        # Unlike the previous release, EN cards now get verified, readable
        # text in the TTS tooltip, including the top-card stack reader.
        try:
            english_ability, ability_source = ability_futures[row['code']].result()
        except Exception as exc:
            print(f'    English rules lookup failed unexpectedly for {row["code"]}: {type(exc).__name__}', flush=True)
            english_ability, ability_source = None, None
        heading = 'ENGLISH ABILITIES (Bushiroad):'
        if not english_ability:
            english_ability, spare_heading = energy_generator_text(row['name'])
            heading = spare_heading or heading
        if english_ability:
            ability_block = f'{heading}\n{english_ability}\n\n'
            print(f'    Readable English ability added to TTS tooltip ({len(english_ability)} chars).', flush=True)
        else:
            ability_block = ('ENGLISH ABILITIES: exact-printing text not verified on the '
                             'official card page; use the card image / official website.\n\n')
        card_info[row['code']] = {
            'face': face,
            'landscape': landscape,
            'description': (
                f'[VG_TOP_CARD]\n'
                f'{row["name"]}\n'
                f'Card number: {row["code"]}\n\n'
                f'{ability_block}'
                f'Image: {quality}\n'
                f'Official card list: https://en.cf-vanguard.com/cardlist/?cardno={quote(row["code"], safe="")}\n'
                f'Deck Log: {EN_DOMAIN}/view/{code}'
            )
        }

    ability_pool.shutdown(wait=True)
    art_pool.shutdown(wait=True)
    title = f'Vanguard Phase 17.2 - English {code}'
    description = f'Official English Bushiroad Deck Log import: {EN_DOMAIN}/view/{code}'
    obj = build_tts_output(title, description, main_deck, ride_deck, unique_order, card_info, g_rows)
    tokens.add_to(sys.modules[__name__], obj,
                  [(c, info['description']) for c, info in card_info.items()])
    dest = save_folder() / f'{title}.json'
    dest.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nREADY - English public-link deck saved:', dest, flush=True)
    write_link_report()
    return dest


# ------------------------ Japanese Deck Log (/ja/) -------------------------

JA_CARD_IMAGE_BASE = 'https://cf-vanguard.com/wordpress/wp-content/images/cardlist/'


def ja_deck_addresses(code: str, jp_site=False):
    """(data address, page link). The two Deck Log websites keep separate decks."""
    if jp_site:
        site = f'https://{JP_SITE_HOST}'
        return f'{site}/system/app/api/view/{code}', f'{site}/view/{code}'
    return f'{EN_DOMAIN}/system/app-ja/api/view/{code}', f'{EN_DOMAIN}/ja/view/{code}'


def get_ja_deck(code: str, jp_site=False):
    api, page = ja_deck_addresses(code, jp_site)
    raw = fetch(api, 4_000_000, 'POST', page)
    data = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data, dict) or not data.get('list'):
        raise ValueError('Deck Log has no cards for this code. Check the link.')
    return data


def resolve_ja_decklog_art(row):
    """Use the exact image file Deck Log names for this printing (never a guess)."""
    path = str(row.get('img') or '').lstrip('/')
    if not re.fullmatch(r'[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.(?:png|jpg|jpeg)', path, re.I):
        raise ValueError(f'Deck Log gave no usable image for {row["code"]}.')
    url = JA_CARD_IMAGE_BASE + path
    width, height = probe_image_url(url, allow_landscape=True)
    delivered = source_to_public_delivery(url)
    delivered, quality = improved_public_japanese_face(url, delivered, width, height)
    landscape = width > height
    return normalized_landscape_face(delivered, landscape), quality, landscape


NEW_SENTINEL_RULE = ('When this card would be moved from (GC) to another zone, '
                     'it is removed from the game by the rules.')


def with_new_sentinel_rule(english):
    """Owner's choice: show the new Sentinel wording, also on text that predates it."""
    if (english and re.search(r'\[CONT\]\s*:\s*Sentinel', english)
            and 'removed from the game by the rules' not in english):
        return f'{english}\n(New Sentinel rule: {NEW_SENTINEL_RULE})'
    return english


def run_decklog_ja(code: str, jp_site=False):
    deck = get_ja_deck(code, jp_site)
    main_deck, ride_deck, chosen = choose_en_zones(deck)
    g_rows = detect_en_gdeck(deck, chosen)
    all_rows = main_deck + ride_deck + g_rows
    rows = {}
    for row in all_rows:
        row['lang'] = 'jp'
        rows.setdefault(row['code'], row)
    unique_order = list(rows)
    link = ja_deck_addresses(code, jp_site)[1]

    from concurrent.futures import ThreadPoolExecutor
    card_info = {}
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix='vg-ja-rules') as pool, \
            ThreadPoolExecutor(max_workers=ART_WORKERS, thread_name_prefix='vg-ja-art') as art_pool:
        def english_for(card_code):
            if same_number_in_english(card_code):
                text, _ = official_english_translation(card_code, timeout=8)
                if text:
                    return text, 'ENGLISH ABILITIES (Bushiroad):'
            else:
                text, heading = name_fallback.base_printing_text(sys.modules[__name__], vgtop_text,
                                                                 rows[card_code]['name'], card_code)
                if text:
                    return text, heading
            text, _ = vgtop_text.english_text(sys.modules[__name__], card_code)
            if text:
                return text, 'ENGLISH ABILITIES (VGTopDecks, unofficial):'
            return name_fallback.english_text(sys.modules[__name__], vgtop_text,
                                              rows[card_code]['name'], card_code)

        abilities = {c: pool.submit(english_for, c) for c in unique_order}
        art = {c: art_pool.submit(with_one_retry, resolve_ja_decklog_art, rows[c])
               for c in unique_order}
        for i, key in enumerate(unique_order, 1):
            row = rows[key]
            print(f'[{i}/{len(unique_order)}] JP {key}', flush=True)
            try:
                face, quality, landscape = art[key].result()
            except Exception as exc:
                face, quality, landscape = name_card(row, exc)
            LINK_REPORT.append({'lang': 'jp', 'code': key, 'source': 'Bushiroad JP',
                                'url': face, 'mode': PUBLIC_DELIVERY})
            try:
                english, heading = abilities[key].result()
            except Exception:
                english, heading = None, ''
            english = with_new_sentinel_rule(english)
            text = (f'{heading}\n{english}' if english
                    else 'ENGLISH ABILITIES: no English text found for this card yet.')
            card_info[key] = {
                'face': face,
                'landscape': landscape,
                'description': (f'[VG_TOP_CARD]\n{row["name"]}\nCard number: {key}\n\n'
                                f'{text}\n\nImage: {quality}\nDeck Log: {link}'),
            }

    title = f'Vanguard Phase 17.2 - Japanese {code}'
    obj = build_tts_output(title, f'Japanese Deck Log import: {link}', main_deck, ride_deck,
                           unique_order, card_info, g_rows)
    tokens.add_to(sys.modules[__name__], obj,
                  [(c, info['description']) for c, info in card_info.items()])
    dest = save_folder() / f'{title}.json'
    dest.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nREADY - Japanese Deck Log deck saved:', dest, flush=True)
    write_link_report()
    return dest


# ---------------- JP ability display verification / stand-alone test ----------------

HAR_RIDE = 'DZ-SS02/001'
HAR_G_UNITS = {'DZ-SS02/017', 'DZ-SS02/018', 'DZ-BT15/004'}
KNOWN_EFFECT_PRINTINGS = {HAR_RIDE, *HAR_G_UNITS}
ABILITY_PATTERN = re.compile(r'(?i)\b(?:AUTO|ACT|CONT|Stride|Magia|Generation Break|Counter[ -]?Blast|Soul[ -]?Blast)\b')


def audit_jp_effects(deck_id: str, main_rows, ride_rows, g_rows, crest_rows, card_info, saved_obj):
    """Inspect card descriptions actually serialized into the TTS Saved Object.

    This distinguishes an empty ability from the normal generic tooltip on a deck pile.
    Produce a separate visual test with individual cards outside any pile.
    """
    card_rows = main_rows + ride_rows + g_rows + crest_rows
    unique_rows = {r['code']: r for r in card_rows}
    contained = {}
    for obj in saved_obj.get('ObjectStates', []):
        for item in obj.get('ContainedObjects', []):
            contained.setdefault(item.get('Nickname'), []).append(item)
        if obj.get('Name') == 'Card':
            contained.setdefault(obj.get('Nickname'), []).append(obj)
    important = [r for r in ride_rows if r['code'] == HAR_RIDE]
    important += [r for r in g_rows if r['code'] in HAR_G_UNITS]
    if not important:
        important = (ride_rows[-1:] + g_rows[:4])
    important += crest_rows[:1]
    important = list({r['code']: r for r in important}.values())
    audit = {'deck_id': deck_id, 'cards': []}
    for row in important:
        code = row['code']
        desc = card_info[code]['description']
        hits = [d for nickname in (row['name'], row['name'] + ' - Crest')
                for d in contained.get(nickname, []) if f'Card number: {code}' in d.get('Description', '')]
        ok = 'ENGLISH ABILITIES (' in desc and bool(ABILITY_PATTERN.search(desc))
        in_json = any(d.get('Description') == desc for d in hits)
        audit['cards'].append({'code': code, 'name': row['name'], 'effect_text_detected': ok,
                               'individual_description_saved_correctly': in_json,
                               'description': desc})
        print('  [ABILITY CHECK]', code, row['name'], '| ability:', 'YES' if ok else 'NO',
              '| card JSON:', 'YES' if in_json else 'NO', flush=True)
    (ROOT / 'phase161_ability_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    # Separate standalone cards for hovering. No duplicates placed in the playable deck.
    back = FINAL_ASSETS / 'card_back.png'
    make_back(back)
    states = []
    for i, row in enumerate(important):
        code = row['code']
        tr = tform_landscape(card_info[code].get('landscape', False))
        tr['posX'] = (i - (len(important) - 1) / 2) * 3
        tr['posZ'] = 0.0
        states.append({
            'Name': 'Card', 'Transform': tr,
            'Nickname': row['name'] + ' [EFFECT TEST]',
            'Description': card_info[code]['description'],
            'CardID': (700 + i) * 100, 'SidewaysCard': card_info[code].get('landscape', False), 'GUID': guid(),
            'CustomDeck': {str(700 + i): {
                'FaceURL': asset_url(card_info[code]['face']),
                'BackURL': asset_url(back), 'NumWidth': 1, 'NumHeight': 1,
                'BackIsHidden': True, 'UniqueBack': False, 'Type': 0,
            }},
        })
    title = f'Vanguard Phase 16.2 - Harri Effect Check {deck_id}'
    test_obj = {'SaveName': title, 'GameMode': '', 'Date': '', 'Table': '', 'Sky': '',
                'Note': '', 'Rules': '', 'PlayerTurn': '', 'ObjectStates': states}
    out = save_folder() / (title + '.json')
    out.write_text(json.dumps(test_obj, ensure_ascii=False, indent=2), encoding='utf-8')
    print('  Individual-card test saved:', out, flush=True)
    if not all(x['effect_text_detected'] and x['individual_description_saved_correctly'] for x in audit['cards'] if x['code'] in KNOWN_EFFECT_PRINTINGS):
        print('  WARNING: Harri or a G unit failed the ability check; see phase161_ability_audit.json.', flush=True)
    return audit


def run_japanese(user_value: str):
    url = (user_value or JP_DEFAULT).strip() or JP_DEFAULT
    if not url.startswith('https://'):
        raise ValueError('A public HTTPS DeeDee deck URL is required.')
    sections = try_read_dd_url(url)
    print('Direct DeeDee URL: main, ride, G and crest sections retrieved.', flush=True)
    classify_unknown_g(sections)
    validate_jp_sections(sections)
    section_report(sections, 'validated Japanese import')
    print(f'Validated Japanese deck: 50 main + {counts(sections)[1]} ride + {sum(q for q,_,_ in sections["G deck"])} G.', flush=True)

    main_rows = [
        {'qty': qty, 'code': code, 'name': name, 'lang': 'jp'}
        for qty, code, name in sections['Main deck']
    ]
    ride_rows = [
        {'qty': qty, 'code': code, 'name': name, 'lang': 'jp'}
        for qty, code, name in sections['Ride deck']
    ]

    g_rows = [{'qty': q, 'code': c, 'name': n, 'lang': 'jp'} for q,c,n in sections.get('G deck', [])]
    crest_rows = [{'qty': q, 'code': c, 'name': n, 'lang': 'jp'} for q,c,n in sections.get('Crests', [])]
    unique_order = []
    seen = set()
    for row in main_rows + ride_rows + g_rows + crest_rows:
        if row['code'] not in seen:
            seen.add(row['code'])
            unique_order.append(row['code'])

    card_info = {}
    print(f'Retrieving {len(unique_order)} distinct Japanese card records...', flush=True)
    for i, code_key in enumerate(unique_order, 1):
        row = next(r for r in main_rows + ride_rows + g_rows + crest_rows if r['code'] == code_key)
        print(f'[{i}/{len(unique_order)}] JP {row["code"]}', flush=True)
        trans = dd_translation(row['code'])
        # The Harri ride card and G units have real skills. If a parsed description
        # contains only website labels (like 'Logos'), treat it as missing.
        if row['code'] in KNOWN_EFFECT_PRINTINGS and trans and not ABILITY_PATTERN.search(trans):
            print('    DeeDee response is not an actual effect for this known card; trying official English.', flush=True)
            trans = None
        trans_source = 'DeeDee'
        trans_source_url = 'https://www.vanguarddeedee-atlas.com/cards/' + row['code']
        if not trans:
            trans, en_url = official_english_translation(row['code'])
            if trans:
                trans_source = 'Bushiroad official English'
                trans_source_url = en_url
        print('    English abilities:', ('OK ('+ trans_source +')') if trans else 'NOT VERIFIED', flush=True)
        if row['code'] in KNOWN_EFFECT_PRINTINGS:
            print('    ABILITY PREVIEW:', (trans[:230].replace('\n', ' ') if trans else '(MISSING)'), flush=True)
        deedee_image = sections.get('_image_sources', {}).get(row['code'], '')
        try:
            face, quality, landscape, image_source = resolve_official_jp_art(row['code'], deedee_image)
            face = normalized_landscape_face(face, landscape)
        except Exception as exc:
            face, quality, landscape = name_card(row, exc)
            image_source = 'name card'
        if landscape:
            quality += ' | landscape normalized to portrait card mesh'
        LINK_REPORT.append({'lang': 'jp', 'code': row['code'], 'source': image_source, 'url': face, 'mode': PUBLIC_DELIVERY})
        desc = [f'Card number: {row["code"]}', f'Quality: {quality}']
        if trans:
            desc.append('\nENGLISH ABILITIES (' + trans_source + '):\n' + trans)
        else:
            desc.append('\nENGLISH ABILITY NOT VERIFIED.\nNo matching source text was confirmed for this printing.')
        desc.append('\nSource: ' + trans_source_url)
        if row['code'].startswith(PREVIEW_PREFIX):
            desc = ['Card number: not announced yet (preview card)', f'Quality: {quality}',
                    '\nENGLISH ABILITIES: not available for this card yet. Read the picture or check DeeDee.']
        card_info[row['code']] = {
            'face': face,
            'landscape': landscape,
            'description': '\n'.join(desc),
            'translation_source': trans_source if trans else 'missing',
        }
        if i < len(unique_order):
            time.sleep(0.1)

    verified_count = sum('ENGLISH ABILITIES (' in card_info[c]['description'] for c in unique_order)
    print(f'Verified English ability descriptions: {verified_count}/{len(unique_order)}', flush=True)
    if verified_count == 0:
        raise RuntimeError('No English abilities were retrieved. A broken translation pipeline is suspected; refusing to save an unusable Japanese deck. Please send the black-window error screenshot.')

    deck_id = url.rstrip('/').split('/')[-1]
    title = f'Vanguard Phase 16.5 - DeeDee {deck_id}'
    description = f'Vanguard DeeDee import: {url}'
    obj = build_tts_output(title, description, main_rows, ride_rows, unique_order, card_info, g_rows, crest_rows)
    tokens.add_to(sys.modules[__name__], obj,
                  [(c, info['description']) for c, info in card_info.items()])
    dest = save_folder() / f'{title}.json'
    dest.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Vanguard face-up stack ability reader included in this saved object.', flush=True)
    # Individual effect test object was for 14.4.3 only; no longer generated.
    report = {
        'deck_url': url,
        'counts': counts(sections),
        'g_count': sum(q for q, _, _ in sections.get('G deck', [])),
        'crest_count': sum(q for q, _, _ in sections.get('Crests', [])),
        'distinct_printings': len(unique_order),
        'translations_found': sum('ENGLISH ABILITIES (' in card_info[c]['description'] for c in unique_order),
        'from_deedee': sum(card_info[c].get('translation_source') == 'DeeDee' for c in unique_order),
        'from_official_english': sum(card_info[c].get('translation_source') == 'Bushiroad official English' for c in unique_order),
        'missing_translation_codes': [c for c in unique_order if card_info[c].get('translation_source') == 'missing'],
    }
    (ROOT / 'phase161_report_jp.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print('\nREADY - Japanese public-link deck saved:', dest, flush=True)
    print('Translations found:', report['translations_found'], '/', len(unique_order), flush=True)
    print('    DeeDee:', report['from_deedee'], '| Bushiroad English backup:', report['from_official_english'], '| Missing:', len(report['missing_translation_codes']), flush=True)
    if report['missing_translation_codes']:
        print('Unverified English text for:', ', '.join(report['missing_translation_codes']), flush=True)
        print('See phase161_report_jp.json for details.', flush=True)
    write_link_report()


def main():
    print('PHASE 16.5 - Landscape crest size correction + online multiplayer artwork')
    print('Supports: Bushiroad English Deck Log + Vanguard DeeDee public URLs')
    print('Images: Bushiroad EN/JP, with exact DeeDee JP fallback, delivered by public', PUBLIC_DELIVERY, '(NO local server).')
    print('Card backs: official Bushiroad image; same public delivery. No Steam Cloud.\n')
    value = input('Paste a deck URL or code.\n- English: Deck Log URL or code like 2JBQD\n- Japanese: DeeDee public deck URL\n> ').strip()
    if not value:
        print('No input given, defaulting to English test code 2JBQD.', flush=True)
        return run_english(EN_DEFAULT)

    host = (urlparse(value).hostname or '').lower()
    if re.fullmatch(r'[A-Za-z0-9]{4,12}', value) or host == 'decklog-en.bushiroad.com':
        return run_english(value)
    if host in ('www.vanguarddeedee-atlas.com', 'vanguarddeedee-atlas.com'):
        return run_japanese(value)
    raise ValueError('Unrecognized input. Use a Bushiroad English Deck Log code/URL or a DeeDee public deck URL.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped.')
    except Exception as exc:
        print('\nSTOPPED:', type(exc).__name__, str(exc), flush=True)
        input('Press Enter to close this window...')
