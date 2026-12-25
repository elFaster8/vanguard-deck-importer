"""Temporary: log which cards mention tokens and whether Bushiroad serves token pictures."""
import json
import re
from urllib.parse import urlencode


def run(old, parsed):
    try:
        for code, card in parsed['cards'].items():
            hits = [m.start() for m in re.finditer(r'(?i)token', card['effect'])]
            if hits:
                start = max(0, hits[0] - 160)
                print(f'[TOKEN] {code} x{len(hits)}: {card["effect"][start:start + 420]!r}', flush=True)
        for number in ('DZ-TBP02/T33EN', 'DZ-TBP02/T53EN', 'DZ-TBP02/T33'):
            try:
                url = old.en_card_api_base(10) + '/card?' + urlencode({'cardno': number})
                raw = old.fetch(url, 2_500_000, accept='application/json', referer=old.EN_CARDLIST, timeout=10)
                card = json.loads(raw.decode('utf-8-sig')).get('card') or {}
                print(f'[TOKEN API] {number}: {json.dumps(card, ensure_ascii=False)[:700]}', flush=True)
            except Exception as exc:
                print(f'[TOKEN API] {number}: {type(exc).__name__}: {str(exc)[:120]}', flush=True)
    except Exception as exc:
        print(f'[TOKEN] probe failed {type(exc).__name__}: {str(exc)[:200]}', flush=True)
