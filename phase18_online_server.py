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
        import phase165_importer as old, vgtop_text
        for run, value in ((lambda: old.run_decklog_ja('14ZY2Q', True), 'ja'),
                           (lambda: old.run_english('https://decklog-en.bushiroad.com/view/1Z94H'), 'en')):
            try:
                run()
                print('PROBE done', value, 'deck grades', len(vgtop_text.DECK_GRADES), flush=True)
            except Exception as exc:
                print('PROBE failed', value, type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
