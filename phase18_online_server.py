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
    def selfcheck():  # TEMPORARY, test branch only
        import json, regular_art
        o = bridge.old
        try:
            items = regular_art._ask(o, '/cards', {'keyword': 'Seraphic Harmony', 'page': 1, 'per_page': 10}).get('items') or []
            print('SELFCHECK official:', [(c.get('card_number'), c.get('card_name')) for c in items], flush=True)
            did = '37c905e7-c193-4643-bbed-dbd0da667907'
            o.run_japanese('https://www.vanguarddeedee-atlas.com/decks/' + did)
            obj = json.loads((bridge.GENERATED / f'Vanguard Phase 16.5 - DeeDee {did}.json').read_text(encoding='utf-8'))
            print('SELFCHECK ok', [(x.get('Name'), str(x.get('Nickname'))[-12:], len(x.get('ContainedObjects', []))) for x in obj['ObjectStates']], flush=True)
            for x in obj['ObjectStates']:
                for c in x.get('ContainedObjects', []):
                    if 'not announced' in c.get('Description', ''):
                        print('SELFCHECK preview card:', c.get('Nickname'), '|', c.get('Description')[:160].replace(chr(10), ' / '), flush=True)
                        return
        except Exception as exc:
            print('SELFCHECK failed', type(exc).__name__, str(exc)[:300], flush=True)
    threading.Thread(target=selfcheck, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
