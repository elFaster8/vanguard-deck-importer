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
        import json
        for did in ('8890ab97-44d5-491f-be12-6466cc23ea0c', '37c905e7-c193-4643-bbed-dbd0da667907'):
            try:
                bridge.old.run_japanese('https://www.vanguarddeedee-atlas.com/decks/' + did)
                path = bridge.GENERATED / f'Vanguard Phase 16.5 - DeeDee {did}.json'
                obj = json.loads(path.read_text(encoding='utf-8'))
                print('SELFCHECK ok', did[:8], [(x.get('Name'), x.get('Nickname'), len(x.get('ContainedObjects', [])))
                                                for x in obj['ObjectStates']], flush=True)
            except Exception as exc:
                print('SELFCHECK failed', did[:8], type(exc).__name__, str(exc)[:300], flush=True)
    threading.Thread(target=selfcheck, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
