"""Verified English-printing art from public card catalogue detail pages.

One lookup per previously unsupported *set/printing*, never image-search guesses.
No hidden APIs. A card is accepted only when the catalogue page identifies
both its card number and printed English card name in a single image alt.
"""
import re
import unicodedata
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import phase165_importer as core

# This can be expanded set-by-set after validation. A set entry works for
# all matching printed card numbers in that release, not single-card hacks.
SET_SLUGS = {
    "DZ-BT16": "parallactic-dawn",
    "BCS2425": "bushiroad-event-cards",
}
CATALOGUE_HOSTS = {"sleevu.app", "www.sleevu.app"}
MEDIA_HOST = "tcgplayer-cdn.tcgplayer.com"
MEDIA_PATTERN = re.compile(r"/product/[0-9]{4,12}_in_1000x1000\.jpg")

def normal(value):
    value=unicodedata.normalize("NFKD",str(value))
    value="".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+"," ",value.casefold()).strip()

def print_page_url(code, name):
    code=str(code).strip().upper()
    name=str(name).strip()
    m=re.fullmatch(r"([A-Z0-9-]{2,24})/([A-Z0-9-]{2,24})",code)
    if not m or not normal(name):
        raise ValueError("Card number and name are required for catalogue lookup")
    set_slug=SET_SLUGS.get(m.group(1))
    if not set_slug:
        raise LookupError("Set has no verified English catalogue mapping")
    if code=="BCS2425/VGS04" and normal(name)=="energy generator":
        name_slug="energy-generator-type-b"
    else:
        name_slug=re.sub(r"[^a-z0-9]+","-",normal(name)).strip("-")
    if not 1<=len(name_slug)<=140:
        raise ValueError("Invalid catalogue card name")
    return ("https://sleevu.app/games/cardfight-vanguard/"+set_slug+"/"+
            name_slug+"-"+code.lower().replace("/","-"))

class PageImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images=[]
    def handle_starttag(self,tag,attrs):
        if tag!="img":
            return
        a=dict(attrs)
        src=a.get("src","")
        alt=a.get("alt","")
        if src and alt:
            self.images.append((src,alt))

@lru_cache(maxsize=512)
def exact_english_face(code, name):
    page=print_page_url(code,name)
    raw=core.fetch(page,limit=1_200_000,accept="text/html,*/*;q=0.8",timeout=16)
    html=raw.decode("utf-8","replace")
    if code.upper() not in html.upper():
        raise ValueError("Catalogue page does not contain the exact printing ID")
    parser=PageImages()
    parser.feed(html)
    expected_name=normal(name)
    for source,alt in parser.images:
        if code.upper() not in alt.upper() or expected_name not in normal(alt):
            continue
        face=urljoin(page,source)
        u=urlparse(face)
        if (u.scheme!="https" or u.hostname!=MEDIA_HOST or u.query or
                u.fragment or u.username or u.password or u.port or
                not MEDIA_PATTERN.fullmatch(u.path)):
            continue
        w,h=core.probe_image_url(face,allow_landscape=True)
        if min(w,h)<280:
            raise ValueError("Catalogue image is too small for a card face")
        crest=("Crest" in name or code.upper()=="BCS2425/VGS04")
        # Crest/landscape art is not reoriented here. The normal TTS renderer
        # will preserve the existing handling for sideways printed cards.
        # This exact TCGplayer product CDN serves valid JPEG card scans directly.
        # The wsrv.nl relay returns HTTP 400 for this domain, so avoid its
        # broken conversion and preserve the original image instead.
        from PIL import Image
        from io import BytesIO
        direct=core.fetch_tts_like_image(face, limit=8_000_000)
        with Image.open(BytesIO(direct)) as im:
            im.load()
            if im.size != (w,h) or im.format not in ("JPEG","PNG"):
                raise ValueError("Direct catalogue image verification mismatch")
        if w>h:
            delivered=rotated_public_url(face)
            quality=f"Original landscape print {w}x{h}, rotated into normal TTS card face (card orientation preserved)"
        else:
            delivered=face
            quality=f"Verified direct English card image {w}x{h} (relay not supported)"
        label="Verified exact-printing English catalogue image; "+quality
        return delivered,label,w>h,face
    raise ValueError("No image on catalogue page matched both card name and printing")

TEST_SERVER = "https://vanguard-deck-importer-test.onrender.com"

def rotated_public_url(source):
    """Make a stable HTTPS image link for sideways cards without using wsrv.nl."""
    u=urlparse(source)
    if (u.scheme!="https" or u.hostname!=MEDIA_HOST or u.query or u.fragment
            or not MEDIA_PATTERN.fullmatch(u.path)):
        raise ValueError("Unrecognized catalogue source for landscape conversion")
    product=re.fullmatch(r"/product/([0-9]{4,12})_in_1000x1000\.jpg",u.path).group(1)
    return TEST_SERVER+"/catalogue-rotate?product="+product

def validate_rotated_url(url):
    from urllib.parse import parse_qs
    u=urlparse(url)
    if (u.scheme!="https" or u.hostname!="vanguard-deck-importer-test.onrender.com"
            or u.port or u.username or u.password or u.fragment
            or u.path!="/catalogue-rotate"):
        raise ValueError("Unknown card image transformation URL")
    q=parse_qs(u.query)
    if set(q)!={"product"} or len(q["product"])!=1:
        raise ValueError("Incorrect card transformation fields")
    product=q["product"][0]
    if not re.fullmatch(r"[0-9]{4,12}",product):
        raise ValueError("Invalid catalogue product number")
    return product

@lru_cache(maxsize=128)
def render_rotated_png(product):
    """Generate the same portrait-normalized face used by original TTS Crests.

    URL is deterministic across free-server restarts. Only a fixed TCGplayer
    card image host can be fetched; no arbitrary image URL/SSRF is accepted.
    """
    if not re.fullmatch(r"[0-9]{4,12}",product):
        raise ValueError("Invalid catalogue product number")
    from io import BytesIO
    from PIL import Image, ImageFilter
    source=f"https://{MEDIA_HOST}/product/{product}_in_1000x1000.jpg"
    data=core.fetch_tts_like_image(source,limit=6_000_000)
    with Image.open(BytesIO(data)) as image:
        image.load()
        if image.format not in ("JPEG","PNG") or not (180<image.height<2200 and 180<image.width<2200):
            raise ValueError("Unexpected catalogue image size/format")
        if image.width <= image.height:
            raise ValueError("Source image is not landscape, cannot normalize")
        portrait=image.convert("RGB").rotate(90,expand=True)
        width=960
        height=round(portrait.height*width/portrait.width)
        portrait=portrait.resize((width,height),Image.Resampling.LANCZOS)
        portrait=portrait.filter(ImageFilter.UnsharpMask(radius=1.0,percent=90,threshold=2))
        out=BytesIO()
        portrait.save(out,"PNG",optimize=True)
        return out.getvalue()

def can_try_first(code):
    """Known collaboration set: avoid slow, consistently broken official EX paths."""
    return bool(re.fullmatch(r"DZ-BT16/EX[0-9]+EN",str(code),re.I))
