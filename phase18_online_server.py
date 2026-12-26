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
        import phase165_importer as old, vgtop_text, name_fallback
        for code, name in (('DZ-BT11/EX21', '\u4eba\u306e\u5fc3\u3092\u77e5\u308b\u65c5\u8def \u30d5\u30ea\u30fc\u30ec\u30f3'),
                           ('DZ-BT11/EX20', '\u9632\u5fa1\u9b54\u6cd5')):
            text = vgtop_text.english_text(old, code)[0]
            heading = 'vgtop'
            if not text:
                text, heading = name_fallback.english_text(old, vgtop_text, name, code)
            print('PROBE', code, heading, 'grade', vgtop_text.GRADES.get(code), repr(str(text)[:200]), flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
