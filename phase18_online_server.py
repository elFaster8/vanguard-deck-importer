"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge



def _diagnose_known_lisciafael_art():
    import phase165_importer as core
    from PIL import Image
    import io
    from urllib.parse import quote
    sources = [
      ('jp_verified', 'DZ-BT16/001'),
      ('english_shop', 'https://yuubies.com/cdn/shop/files/DZ-BT16_001.png?v=1793350053&width=533'),
      ('english_shop_1024', 'https://yuubies.com/cdn/shop/files/DZ-BT16_001.png?v=1793350053&width=1024'),
      ('crossref', 'https://dingdongdb.me/vanguard/cards/DZ-BT16%2F001EN'),
    ]
    for label,url in sources:
        try:
            if label=='jp_verified':
                res=core.resolve_official_jp_art(url)
                print('ART-PROBE',label,res[0][:130],res[1][:100],flush=True)
                continue
            data=core.fetch(url,2_500_000,accept='text/html,image/*,*/*;q=0.8',timeout=16)
            if label=='crossref':
                html=data.decode('utf-8','replace')
                for needle in ('Other Printings','DZ-BT16%2F001','DZ-BT16/001','Moonflower Stealth Princess'):
                    print('ART-PROBE',label,needle,needle.lower() in html.lower(),flush=True)
                print('ART-PROBE',label,'length',len(data),'html_hint',html[:180].replace('\\n',' '),flush=True)
            else:
                with Image.open(io.BytesIO(data)) as im:
                    im.load()
                    print('ART-PROBE',label,im.format,im.size,'bytes',len(data),flush=True)
        except Exception as exc:
            print('ART-PROBE-FAIL',label,type(exc).__name__,str(exc)[:160],flush=True)

    try:
        import vgtop_importer
        import phase165_importer as core
        url='https://vgtopdecks.com/decks/copy-of-lisciafael-fantome-38508580'
        parsed=vgtop_importer.inspect_public_deck(url)
        candidate=parsed['cards'].get('DZ-BT16/001EN',{})
        print('LISCIA-SELECTED',repr(candidate.get('image')), 'card',candidate.get('name'),
              'counts',parsed['counts'],flush=True)
        path=vgtop_importer.create_tts_deck(url)
        records=[x for x in core.LINK_REPORT if x.get('code')=='DZ-BT16/001EN']
        print('LISCIA-SMOKE-PASS',path.name, 'art',records[-1] if records else None,
              'total_printings',len(parsed['cards']),flush=True)
    except Exception as exc:
        import traceback
        print('LISCIA-SMOKE-FAIL',type(exc).__name__,str(exc)[:350],flush=True)
        traceback.print_exc()

def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading
    threading.Thread(target=_diagnose_known_lisciafael_art,daemon=True).start()
    server.serve_forever()

if __name__ == '__main__':
    main()
