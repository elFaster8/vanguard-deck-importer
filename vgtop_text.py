"""English card text from VGTopDecks (community translation), looked up by card number."""
import json
import re
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen

SITE = 'https://vgtopdecks.com'
ROW = re.compile(r'[0-9a-f]{1,6}:(?=[\[{])')
GRADES = {}  # card number -> grade; the table's RIDE button needs it
DECK_GRADES = {}  # card number -> grade as Deck Log itself lists it: the surest source
GRADE_LABEL = re.compile(r'\bGrade\s*([0-5])\s*Grade\b')  # the stat box: value, then its label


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


ROW_HEAD = re.compile(rb'([0-9a-f]*):(?:T([0-9a-f]+),)?')


def _long_strings(stream):
    """The separately stored texts by row id. Read row by row: a text row has no line break
    after it, so the next row can start right after any letter."""
    data, found, pos = stream.encode('utf-8'), {}, 0
    while pos < len(data):
        head = ROW_HEAD.match(data, pos)
        if head and head.group(2):
            end = head.end() + int(head.group(2), 16)
            found[head.group(1).decode()] = data[head.end():end].decode('utf-8', 'ignore')
            pos = end
        else:
            pos = data.find(b'\n', pos) + 1 or len(data)
    return found


def _resolve(text, stream):
    """Long strings are stored separately and referenced as $<row>."""
    ref = re.fullmatch(r'\$([0-9a-f]{1,6})', text or '')
    if not ref:
        return text or ''
    found = _long_strings(stream).get(ref.group(1))
    if found is not None:
        return found
    head = re.search(r'(?<![0-9a-f])' + ref.group(1) + r':T([0-9a-f]+),', stream)
    if not head:
        return ''
    size = int(head.group(1), 16)
    return stream[head.end():head.end() + size].encode('utf-8')[:size].decode('utf-8', 'ignore')


MARKERS = re.compile(r'\[(?:AUTO|ACT|CONT)\]')


def _rows(stream):
    """Data rows by id, so references between them can be followed."""
    decoder, rows, end = json.JSONDecoder(), {}, 0
    for hit in ROW.finditer(stream):
        if hit.start() < end:
            continue
        try:
            value, end = decoder.raw_decode(stream, hit.end())
        except ValueError:
            continue
        rows[hit.group(0)[:-1]] = value
    return rows


def _icon(props):
    """Name of an effect icon image, written like the card does: [AUTO], [VC]."""
    src = unquote(str(props.get('src') or ''))
    if '/effect-icons/' not in src:
        return ''
    path = unquote(src.split('/effect-icons/', 1)[1].split('&')[0].split('?')[0])
    name = path.rsplit('/', 1)[-1].rsplit('.', 1)[0]
    name = re.sub(r'(?: mini)?(?: icon)$', '', re.sub(r'SP$', '', name), flags=re.I).strip()
    return f'[{name.replace("1 per turn", "1/Turn")}]'


def _render(node, rows, stream, blocks, seen=()):
    """Turn the page's element tree into text; remember the text of every box."""
    if isinstance(node, str):
        ref = re.fullmatch(r'\$L?([0-9a-f]{1,6})', node)
        if ref:
            key = ref.group(1)
            if key in rows and key not in seen:
                return _render(rows[key], rows, stream, blocks, seen + (key,))
            return _resolve(node, stream)
        return '' if node.startswith('$') else node
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        return str(node)
    if isinstance(node, list):
        if len(node) == 4 and node[0] == '$' and isinstance(node[3], dict):
            tag, props = node[1], node[3]
            icon = _icon(props)
            if icon:
                return icon
            if tag == 'br':
                return '\n'
            text = _render(props.get('children'), rows, stream, blocks, seen)
            if tag in ('div', 'p', 'li'):
                blocks.append(text)
                return '\n' + text + '\n'
            return text
        return ''.join(_render(item, rows, stream, blocks, seen) for item in node)
    return ''


def _tidy(text):
    text = re.sub(r'\[\[([^\[\]]*)\]\]', r'[\1]', text).replace('[ePower]', '[Power]').replace('[eShield]', '[Shield]')
    text = re.sub(r'[ \t]+', ' ', text)
    return re.sub(r' *\n[ \n]*', '\n', text).strip()


def _line_boxes(node, found):
    """Elements whose children are effect lines (keys "line-0", "line-1", ...), in page order.

    Searches every property: cards with a New/Old effect switch pass both boxes
    as properties rather than children.
    """
    if isinstance(node, list):
        if len(node) == 4 and node[0] == '$' and isinstance(node[3], dict):
            children = node[3].get('children')
            if isinstance(children, list) and any(
                    isinstance(c, list) and len(c) == 4 and c[0] == '$' and str(c[2]).startswith('line-')
                    for c in children):
                found.append(node)
                return
        for item in node:
            _line_boxes(item, found)
    elif isinstance(node, dict):
        for item in node.values():
            _line_boxes(item, found)


def _effect_from_page(stream):
    """The smallest box on the card page that holds every ability marker."""
    rows, blocks = _rows(stream), []
    boxes = []
    for value in rows.values():
        _line_boxes(value, boxes)
    for box in boxes:  # the new effect comes first when there are two
        text = _tidy(_render(box, rows, stream, []))
        if MARKERS.search(text) and len(text) <= 3000:
            return text
    for value in list(rows.values()):
        _render(value, rows, stream, blocks)
    blocks = [_tidy(b) for b in blocks]
    total = max((len(MARKERS.findall(b)) for b in blocks), default=0)
    if not total:
        return ''
    best = [b for b in blocks if len(MARKERS.findall(b)) == total and len(b) >= 40]
    return min(best, key=len) if best and len(min(best, key=len)) <= 3000 else ''


def card_grade(page, stream):
    """The grade shown on a card page, or None."""
    visible = re.sub(r'<(script|style)\b.*?</\1\s*>', ' ', page, flags=re.S | re.I)
    found = GRADE_LABEL.search(re.sub(r'<[^>]*>', ' ', visible))
    if not found:
        rows = _rows(stream)
        for value in rows.values():
            found = GRADE_LABEL.search(_render(value, rows, stream, []))
            if found:
                break
    return int(found.group(1)) if found else None


def page_text(old, slug, timeout=12):
    """Effect from one known card page: (text, url) or (None, None)."""
    url = f'{SITE}/cards/{slug}'
    try:
        _, stream, _ = _read(old, url, timeout)
        effect = _effect_from_page(stream)
    except Exception as exc:
        print(f'    VGTopDecks card page failed: {type(exc).__name__}: {str(exc)[:80]} {url}', flush=True)
        return None, None
    return (effect, url) if effect else (None, None)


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
    exact = [str(o.get('id')) for o in objects if o.get('cardName') and o.get('id')
             and code in {str(p.get('cardNo') or '').upper() for p in o.get('prints') or [] if isinstance(p, dict)}]
    slugs = [s for s in dict.fromkeys(exact) if re.fullmatch(r'[a-z0-9][a-z0-9-]*', s)]
    card_stream = ''
    for slug in slugs[:2]:
        url = f'{SITE}/cards/{slug}'
        try:
            card_page, card_stream, _ = _read(old, url, timeout)
            grade = card_grade(card_page, card_stream)
            if grade is not None:
                GRADES[code] = grade
            effect = _effect_from_page(card_stream)
        except Exception as exc:
            print(f'    VGTopDecks card page failed: {type(exc).__name__}: {str(exc)[:80]} {url}', flush=True)
            continue
        if effect:
            print(f'    VGTopDecks English text found: {code}', flush=True)
            return effect, url
    found = [str(o.get('id')) for o in objects if o.get('cardName') and o.get('id')]
    print(f'    VGTopDecks: no text for {code} (matching {len(slugs)}, listed {found[:3]})', flush=True)
    return None, None
