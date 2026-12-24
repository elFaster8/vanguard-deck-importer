"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge


def _probe_vgtop_once():
    """One-time public-page integration diagnostic on TEST server only.

    Logs short structural excerpts, not full cards or any credentials.
    This is temporary until a field-validated parser replaces it.
    """
    import re
    import phase165_importer as core
    cases = {
        'dualis': 'https://vgtopdecks.com/cards/formulights-zov-gorleon-formulights-sign-combination',
        'deck': 'https://vgtopdecks.com/decks/my-deck-72315136',
    }
    for name, url in cases.items():
        try:
            data = core.fetch(url, limit=2_500_000, accept='text/html,*/*;q=0.8', timeout=18)
            content = data.decode('utf-8', 'replace')
            tokens = ['VL-SS02/005', 'Card Abilities', 'Ride Deck', '__next_f', '__NEXT_DATA__', 'Formulights', 'application/ld+json']
            print('VGTOP-PROBE', name, 'bytes', len(data),
                  'tokens', {t:content.count(t) for t in tokens}, flush=True)
            for token in ['VL-SS02/005', 'Card Abilities', 'Ride Deck', 'Formulights']:
                pos = content.find(token)
                if pos != -1:
                    print('VGTOP-EXCERPT',name, token,
                          re.sub(r'\\s+', ' ', content[max(0,pos-220):pos+420])[:640], flush=True)
        except Exception as exc:
            print('VGTOP-PROBE-ERROR',name,type(exc).__name__,str(exc)[:170], flush=True)

def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    _probe_vgtop_once()
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    server.serve_forever()

if __name__ == '__main__':
    main()
