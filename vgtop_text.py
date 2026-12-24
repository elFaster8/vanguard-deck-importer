"""English card text from VGTopDecks (community translation), looked up by card number."""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SITE = 'https://vgtopdecks.com'
ROW = re.compile(r'[0-9a-f]{1,6}:(?=[\[{])')
_logged = []


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _search_data(url, timeout):
    """The results arrive as a separate data request, the same one a browser makes."""
    request = Request(url, headers={'RSC': '1', 'Accept': 'text/x-component', 'User-Agent':
                      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36'})
    with urlopen(request, timeout=timeout) as response:
        return response.read(3_000_000).decode('utf-8', 'replace')


def _parse(stream):
    decoder, objects, end = json.JSONDecoder(), [], 0
    for hit in ROW.finditer(stream):
        if hit.start() < end:
            continue
        try:
            value, end = decoder.raw_decode(stream, hit.end())
        except ValueError:
            continue
        objects.extend(_walk(value))
    return objects


def _read(old, url, timeout):
    """Fetch a page; return its embedded data objects and the raw data stream."""
    page = old.fetch(url, 3_000_000, accept='text/html,*/*;q=0.8', timeout=timeout).decode('utf-8', 'replace')
    stream = ''.join(old._deedee_flight_strings(page))
    objects = _parse(stream)
    return page, stream, objects


def _resolve(text, stream):
    """Long strings are stored separately and referenced as $<row>."""
    ref = re.fullmatch(r'\$([0-9a-f]{1,6})', text or '')
    if not ref:
        return text or ''
    head = re.search(r'(?<![0-9a-f])' + ref.group(1) + r':T([0-9a-f]+),', stream)
    if not head:
        return ''
    size = int(head.group(1), 16)
    return stream[head.end():head.end() + size].encode('utf-8')[:size].decode('utf-8', 'ignore')


def _effect_for(code, objects, stream):
    """Effect text of the one record that itself contains this exact card number."""
    found = set()
    for obj in objects:
        info = obj.get('cardInfo') if isinstance(obj.get('cardInfo'), dict) else obj
        if not isinstance(info.get('effectText'), str):
            continue
        numbers = {str(n.get('cardNo') or '').upper() for n in _walk(obj)}
        if code in numbers:
            text = _resolve(info['effectText'], stream).strip()
            if text:
                found.add(text)
    return found.pop() if len(found) == 1 else ''


def english_text(old, code, timeout=12):
    """Return (effect, card page URL), or (None, None)."""
    code = code.strip().upper()
    search = SITE + '/cards?' + urlencode({'q': code})
    try:
        page = stream = _search_data(search, timeout)
        objects = _parse(stream)
    except Exception as exc:
        print(f'    VGTopDecks search failed for {code}: {type(exc).__name__}: {str(exc)[:100]} {search}', flush=True)
        return None, None
    slugs = [str(o.get('id')) for o in objects if o.get('cardName') and o.get('id')]
    # Only real card-page links: picture addresses also contain "/cards/".
    slugs += re.findall(r'["\'](?:https://(?:www\.)?vgtopdecks\.com)?/cards/([a-z0-9][a-z0-9-]*)\\?["\']', page)
    slugs += [str(o['slug']) for o in objects if isinstance(o.get('slug'), str)]
    slugs = [s for s in dict.fromkeys(slugs) if re.fullmatch(r'[a-z0-9][a-z0-9-]*', s)]
    card_stream = ''
    for slug in slugs[:6]:
        url = f'{SITE}/cards/{slug}'
        try:
            _, card_stream, card_objects = _read(old, url, timeout)
            effect = _effect_for(code, card_objects, card_stream)
        except Exception as exc:
            print(f'    VGTopDecks card page failed: {type(exc).__name__}: {str(exc)[:80]} {url}', flush=True)
            continue
        if effect:
            print(f'    VGTopDecks English text found: {code}', flush=True)
            return effect[:4000], url
    print(f'    VGTopDecks: no text for {code} ({len(slugs)} results)', flush=True)
    if not _logged:
        # Diagnostics for the first miss only.
        _logged.append(code)
        print(f'[VGTop search] data={len(stream)} slugs={slugs[:8]}', flush=True)
        at = stream.find('cardName')
        start = max(0, at - 500) if at >= 0 else 0
        for i in range(start, min(len(stream), start + 3600), 900):
            print(f'[VGTop search] {stream[i:i + 900]!r}', flush=True)
        print(f'[VGTop card] data={len(card_stream)}', flush=True)
        for word in (code.split('/')[0], 'AUTO', 'ffect'):
            at = card_stream.find(word)
            if at >= 0:
                print(f'[VGTop card] {word}: {card_stream[max(0, at - 250):at + 550]!r}', flush=True)
    return None, None
