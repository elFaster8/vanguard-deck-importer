"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge


def _probe_vgtop_once():
    """Temporary read-only VGTopDecks public-page integration checks."""
    import vgtop_importer as vgtop
    for name, url in (
        ('dual', 'https://vgtopdecks.com/decks/my-deck-72315136'),
        ('full', 'https://vgtopdecks.com/decks/estacion-52282144'),
    ):
        try:
            parsed = vgtop.inspect_public_deck(url)
            print('VGTOP-PARSE', name, 'counts', parsed['counts'],
                  'printings', len(parsed['cards']), 'dualis', parsed['dualis'], flush=True)
            for card in list(parsed['cards'].values())[:3]:
                print('VGTOP-CARD', card['code'], 'type', card['type'],
                      'image', card['image'], 'effect_length', len(card['effect']),
                      'effect_start', repr(card['effect'][:190]),
                      'effect_end', repr(card['effect'][-240:]), flush=True)
        except Exception as exc:
            print('VGTOP-PARSE-ERROR', name, type(exc).__name__, str(exc)[:300], flush=True)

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
