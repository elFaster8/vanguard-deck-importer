"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge



def _diagnose_shiranui_once():
    try:
        import phase165_importer as core
        row = {'code':'D-SS09/002EN-R',
               'img':'dss09/dss09_tdr_002.png',
               'name':'Stealth Dragon, Genkai'}
        face, label, sideways = core.resolve_official_en_art(row)
        core.ensure_deliverable_url(face)
        print('EN-SHIRANUI-SMOKE-PASS',row['code'],'art',face[:240],
              'quality',label,'landscape',sideways, flush=True)
        core.run_english('33V8U')
        print('EN-FULL-DECK-REGRESSION-PASS', '33V8U', flush=True)
    except Exception as exc:
        import traceback
        print('EN-SHIRANUI-SMOKE-FAIL',type(exc).__name__,str(exc)[:250],flush=True)
        traceback.print_exc()

def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading
    threading.Thread(target=_diagnose_shiranui_once,daemon=True,
                     name='one-time-shiranui-art-check').start()
    server.serve_forever()

if __name__ == '__main__':
    main()
