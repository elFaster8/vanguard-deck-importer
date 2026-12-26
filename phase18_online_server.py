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
        import re, phase165_importer as old
        from urllib.parse import urljoin
        try:
            base = old.EN_CARDLIST
            page = old.fetch(base + '?cardno=DZ-BT01/010EN', 3_000_000, accept='text/html,*/*;q=0.8',
                             timeout=20).decode('utf-8', 'replace')
            refs = sorted(set(re.findall(r'["\'(]([^"\'()\s]+\.(?:png|svg|webp|gif|js|css)(?:\?[^"\'()\s]*)?)', page)))
            print('PROBE page refs', len(refs), flush=True)
            found = set()
            for ref in refs:
                url = urljoin(base, ref)
                if re.search(r'icon|circle|_vc|_rc|_gc|/gc|/vc', ref, re.I):
                    found.add(url)
                if re.search(r'\.(js|css)', ref) and 'en.cf-vanguard.com' in url:
                    try:
                        text = old.fetch(url, 3_000_000, accept='*/*', timeout=20).decode('utf-8', 'replace')
                    except Exception as exc:
                        print('PROBE skip', url, type(exc).__name__, flush=True)
                        continue
                    hits = re.findall(r'[^"\'()\s]*(?:icon|_vc|_rc|_gc|\(GC\)|circle)[^"\'()\s]*\.(?:png|svg|webp|gif)', text, re.I)
                    if hits:
                        print('PROBE in', url, sorted(set(hits))[:25], flush=True)
                        found.update(urljoin(url, h) for h in hits)
                    for near in re.findall(r'.{0,80}\(GC\).{0,80}', text)[:3]:
                        print('PROBE near', near, flush=True)
            for url in sorted(found)[:60]:
                print('PROBE icon', url, flush=True)
            print('PROBE done', flush=True)
        except Exception as exc:
            print('PROBE failed', type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
