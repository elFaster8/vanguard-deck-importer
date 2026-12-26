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
    import threading, probe_dump  # TEMPORARY
    threading.Thread(target=probe_dump.run, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
