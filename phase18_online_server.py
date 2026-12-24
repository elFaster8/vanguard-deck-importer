"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge


def _test_vgtop_import_once():
    """TEST BRANCH ONLY: one complete-deck smoke test, then done."""
    try:
        import vgtop_importer as vgtop
        import phase165_importer as core
        preview = 'https://img.vgtopdecks.com/uploads/cards/leak-d98a6b8f6793d48a93fcc1ad253df216.webp'
        w, h = core.probe_image_url(preview, allow_landscape=True)
        delivered = core.source_to_public_delivery(preview)
        print('VGTOP-SMOKE dualis image',w,h,'delivery',delivered[:95],flush=True)
        path = vgtop.create_tts_deck('https://vgtopdecks.com/decks/estacion-52282144')
        print('VGTOP-SMOKE PASS complete deck:',path.name,flush=True)
    except Exception as exc:
        import traceback
        print('VGTOP-SMOKE FAIL',type(exc).__name__,str(exc)[:450],flush=True)
        traceback.print_exc()


def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading
    threading.Thread(target=_test_vgtop_import_once, daemon=True, name='one-time-vgtop-smoke').start()
    server.serve_forever()

if __name__ == '__main__':
    main()
