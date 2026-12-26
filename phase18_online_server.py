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
        import json, re, glob, phase165_importer as old
        try:
            old.run_decklog_ja('14ZY2Q', True)
            path = glob.glob('generated/*14ZY2Q*.json')[0]
            seen, pending = set(), list(json.load(open(path, encoding='utf-8'))['ObjectStates'])
            while pending:
                item = pending.pop()
                pending += item.get('ContainedObjects') or []
                text = str(item.get('Description') or '')
                number = re.search(r'Card number: (\S+)', text)
                if item.get('Name') != 'Card' or not number or number.group(1) in seen:
                    continue
                seen.add(number.group(1))
                grade = re.search(r'\nGrade: (\d)', text)
                body = text.split('\n\n', 1)[-1].replace('\n', ' ')
                print('PROBE', number.group(1), 'g', grade and grade.group(1), body[:130], flush=True)
            print('PROBE done', len(seen), flush=True)
        except Exception as exc:
            print('PROBE failed', type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
