"""Render test server entrypoint for the Vanguard Tabletop Simulator importer.

The reusable URL parsers and artwork fallbacks live in phase17_bridge,
phase165_importer and vgtop_catalogue_art; no expensive network test runs
during ordinary cold starts.
"""
import os
import phase17_bridge as bridge


def main():
    host = '0.0.0.0'
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading

    def probe():  # TEMPORARY
        try:
            import phase165_importer as old, vgtop_importer
            url = 'https://vgtopdecks.com/decks/brandt-gate-deck-61152373'
            page = old.fetch(url, 6_000_000, accept='text/html,*/*;q=0.8', timeout=30).decode('utf-8', 'replace')
            raw = vgtop_importer._extract_deck_cards(page, url)
            pointers = {str(r.get('cardNo')).upper(): r['cardPrint']['cardInfo'].get('effectText') for r in raw
                        if str(r['cardPrint']['cardInfo'].get('effectText') or '').startswith('$')}
            deck = vgtop_importer.parse_deck_html(page, url)
            print('PROBE cards', len(deck['cards']), 'pointers', len(pointers), flush=True)
            for code, pointer in pointers.items():
                text = deck['cards'][code]['effect']
                print('PROBE', code, pointer, len(text), repr(text[:90]), '...', repr(text[-60:]), flush=True)
            empty = [c for c, r in deck['cards'].items() if not r['effect'].strip()]
            print('PROBE no text', empty, flush=True)
        except Exception as exc:
            print('PROBE failed', type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
