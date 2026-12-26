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
        import regular_art, name_fallback
        o = bridge.old
        try:
            for code, name in (('D-BT08/FR14EN', 'Hurry and Join, Loyal Servants'),
                               ('D-BT08/FR11EN', ''), ('D-BT11/FR11EN', '')):
                print('SELFCHECK en', code, regular_art.english_candidates(o, code, name), flush=True)
            found = regular_art.find(o, 'D-BT08/FR14EN', 'Hurry and Join, Loyal Servants')
            print('SELFCHECK en face:', found and found[0], flush=True)
            jp = '\u30d6\u30e9\u30b9\u30bf\u30fc\u30fb\u30d6\u30ec\u30fc\u30c9'
            rows = name_fallback._page(jp, 1)
            print('SELFCHECK jp rows:', len(rows), sorted(rows[0]) if rows else None, flush=True)
            print('SELFCHECK jp numbers:', [(r.get('card_number'), r.get('img')) for r in rows[:8]], flush=True)
            found = regular_art.find(o, 'D-BT01/ZZZ', jp, 'jp')
            print('SELFCHECK jp face:', found and found[0], flush=True)
        except Exception as exc:
            print('SELFCHECK failed:', type(exc).__name__, str(exc)[:300], flush=True)
    threading.Thread(target=selfcheck, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
