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
        import json, phase165_importer as old, name_fallback
        from urllib.parse import urlencode
        try:
            deck = old.get_ja_deck('14ZY2Q', True)
            for item in deck.get('p_list', []):
                print('PROBE deck', json.dumps(item, ensure_ascii=False)[:900], flush=True)
            name = deck['p_list'][3]['name']
            for row in name_fallback._page(name, 1)[:2]:
                print('PROBE search', json.dumps(row, ensure_ascii=False)[:900], flush=True)
            url = old.en_card_api_base(8) + '/card?' + urlencode({'cardno': 'DZ-BT11/EX21EN'})
            card = json.loads(old.fetch(url, 2_500_000, accept='application/json',
                                        referer=old.EN_CARDLIST, timeout=8).decode('utf-8-sig')).get('card')
            print('PROBE official', json.dumps(card, ensure_ascii=False)[:900], flush=True)
        except Exception as exc:
            print('PROBE failed', type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
