"""Temporary: log how Deck Log's own card search is called, so reprints can be looked up by name."""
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
        page = _get(BASE)
        scripts = re.findall(r'<script[^>]+src=["\']([^"\']+\.js[^"\']*)', page)
        print(f'[PROBE] scripts={scripts[:12]}', flush=True)
        for src in scripts[:12]:
            url = urljoin(BASE, src)
            if 'bushiroad.com' not in url:
                continue
            code, shown = _get(url), 0
            for hit in re.finditer(r'api/(?:search|suggest|cardsearch)|keyword_type', code):
                print(f'[PROBE] {src[-40:]} {code[max(0, hit.start() - 300):hit.start() + 500]!r}', flush=True)
                shown += 1
                if shown >= 6:
                    break
    except Exception as exc:
        print(f'[PROBE] failed {type(exc).__name__}: {str(exc)[:200]}', flush=True)
