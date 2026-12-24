"""Temporary: log how Deck Log's own card search is called, so reprints can be looked up by name."""
import json
import re
import urllib.request
from urllib.parse import urljoin

BASE = 'https://decklog-en.bushiroad.com/ja/'
_done = []


def _get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': BASE})
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.read().decode('utf-8', 'replace')


def run():
    if _done:
        return
    _done.append(1)
    try:
        scripts = []
        for start in (BASE, 'https://decklog-en.bushiroad.com/', BASE + 'create?c=101'):
            try:
                page = _get(start)
            except Exception as exc:
                print(f'[PROBE] {start} {type(exc).__name__}: {str(exc)[:120]}', flush=True)
                continue
            found = re.findall(r'(?:src|href)=["\']?([^"\'\s>]+\.js[^"\'\s>]*)', page)
            print(f'[PROBE] {start} len={len(page)} js={found[:12]}', flush=True)
            if not found:
                print(f'[PROBE] page {page[:900]!r}', flush=True)
                print(f'[PROBE] tail {page[-900:]!r}', flush=True)
            scripts += [urljoin(start, src) for src in found]
        scripts = list(dict.fromkeys(scripts))
        chunk = next((u for u in scripts if 'chunk-2d21ef2c' in u), '')
        code = _get(chunk) if chunk else ''
        for pattern in (r'form_p:\{', r'form_p\.deck_param|deck_param1:', r's_keyword_type[:=]', r'keyword_type[:=]\[', r'this\.form_p=\{'):
            for hit in list(re.finditer(pattern, code))[:2]:
                print(f'[PROBE] form {code[max(0, hit.start() - 250):hit.start() + 550]!r}', flush=True)
        name = '\u56db\u7cbe\u7e54\u308a\u6210\u3059\u6e05\u6d44\u306e\u76fe'
        for param in ({'keyword': name, 'keyword_type': ['name']},
                      {'keyword': name, 'keyword_type': ['name'], 'deck_param1': 'D', 'deck_param2': ''}):
            body = json.dumps({'param': param, 'page': 1}).encode()
            request = urllib.request.Request('https://decklog-en.bushiroad.com/system/app-ja/api/search/101', data=body,
                headers={'User-Agent': 'Mozilla/5.0', 'Referer': BASE, 'Content-Type': 'application/json'})
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    text = response.read().decode('utf-8', 'replace')
                rows = json.loads(text)
                numbers = [r.get('card_number') for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None
                print(f'[PROBE] search {sorted(param)} count={numbers and len(numbers)} numbers={numbers and numbers[:30]} raw={text[:600]!r}', flush=True)
            except Exception as exc:
                print(f'[PROBE] search {sorted(param)} {type(exc).__name__}: {str(exc)[:200]}', flush=True)
    except Exception as exc:
        print(f'[PROBE] failed {type(exc).__name__}: {str(exc)[:200]}', flush=True)
