"""TEMPORARY: log the real picture size each site offers for a few cards."""
import io, json, re
from urllib.parse import urlencode
from PIL import Image
import phase165_importer as core
import vgtop_catalogue_art as cat
import vgtop_text

def say(*a):
    print('ARTPROBE', *a, flush=True)

def size(label, url):
    try:
        raw = core.fetch_tts_like_image(url, limit=12_000_000)
        with Image.open(io.BytesIO(raw)) as im:
            say(label, f'{im.width}x{im.height}', len(raw) // 1024, 'KB', url)
        return True
    except Exception as exc:
        say(label, 'none', type(exc).__name__, str(exc)[:80], url)

def run():
    cat.SET_SLUGS.update({'DZ-BT01': 'fated-clash', 'DZ-BT05': 'omniscient-awakening',
                          'DZ-BT13': 'parallactic-clash'})
    for code in ('DZ-BT01/001', 'DZ-BT05/005', 'DZ-BT13/001', 'DZ-BT16/001'):
        name = ''
        try:
            url = core.en_card_api_base(10) + '/card?' + urlencode({'cardno': code + 'EN'})
            card = json.loads(core.fetch(url, 2_500_000, accept='application/json',
                              referer=core.EN_CARDLIST, timeout=10).decode('utf-8-sig'))['card']
            name = card['card_name']
            pic = str(card.get('picture') or '').split('cardlist/')[-1].lstrip('/')
            size(f'{code} officialEN', 'https://en.cf-vanguard.com/wordpress/wp-content/images/cardlist/' + pic)
        except Exception as exc:
            say(code, 'officialEN lookup failed', str(exc)[:80])
        any(size(f'{code} officialJP', u) for u in core.jp_image_candidates(code)[:6])
        group, number = code.lower().split('/')
        size(f'{code} deedeeJP', f'https://img.vanguarddeedee-atlas.com/jp/{group}/{number}.webp')
        try:
            face = cat.exact_english_face(code + 'EN', name)[3]
            size(f'{code} tcgplayerEN', face)
        except Exception as exc:
            say(code, 'tcgplayerEN none', str(exc)[:80])
        try:
            stream = vgtop_text._search_data('https://vgtopdecks.com/cards?' + urlencode({'q': code}), 12)
            paths = re.findall(r'(?:https://[A-Za-z0-9.-]+)?/(?:uploads/)?cards/[A-Za-z0-9._/-]+\.(?:png|jpg|jpeg|webp)', stream)
            say(code, 'vgtop picture links:', list(dict.fromkeys(paths))[:4])
            for p in list(dict.fromkeys(paths))[:2]:
                size(f'{code} vgtop', p if p.startswith('http') else 'https://vgtopdecks.com' + p)
        except Exception as exc:
            say(code, 'vgtop failed', str(exc)[:80])
    say('done')
