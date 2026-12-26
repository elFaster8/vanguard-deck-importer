"""Phase 18 Render cloud backend (derived from tested Phase 17.2 bridge).

The TTS object sends a DeckLog or DeeDee URL to a Render web endpoint; this bridge uses
our verified Phase16.5 Python import logic, returning the generated TTS objects
for TTS to spawn. All image URLs remain PUBLIC HTTPS, not local.
"""
import argparse
import copy
import json
import re
import secrets
import threading
import time
import os
import traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import phase165_importer as old
import playmat
import vgtop_importer as vgtop
import vgtop_missing_art as missing_art
import vgtop_catalogue_art as catalogue

# The in-game object has no command-line input. Never block a deck job on input().
old.INTERACTIVE_MODE = False

ROOT = Path(__file__).resolve().parent
GENERATED = ROOT / 'generated'
GENERATED.mkdir(exist_ok=True)
old.save_folder = lambda: GENERATED
old.ROOT = ROOT

HOST='127.0.0.1'
PORT=18871
jobs={}
lock=threading.RLock()
current_job=None
starts=[]
waiting=[]  # imports queued behind the running one
MAX_WAITING=8


def parse_url(value):
    value=value.strip()
    if re.fullmatch(r'[A-Za-z0-9]{4,12}',value):
        return 'en',value
    u=urlparse(value)
    if u.scheme!='https' or u.username or u.password or u.port:
        raise ValueError('Use a valid HTTPS Deck Log or DeeDee deck link.')
    host=(u.hostname or '').lower()
    if host in ('decklog-en.bushiroad.com','decklog.bushiroad.com') and re.fullmatch(r'/(?:[a-z]{2}/)?view/[A-Za-z0-9]{4,12}/?',u.path):
        return 'en',value
    if host in ('www.vanguarddeedee-atlas.com','vanguarddeedee-atlas.com') and re.fullmatch(r'/decks/[0-9a-fA-F-]{36}/?',u.path):
        return 'jp',value
    if host in ('www.vgtopdecks.com','vgtopdecks.com'):
        return 'vgtop',vgtop.valid_url(value)
    raise ValueError('Supported: Bushiroad Deck Log (English or Japanese site), DeeDee, and public VGTopDecks deck URLs.')


def worker(jid, kind, source):
    global current_job
    try:
        print('\nIMPORT:',source,flush=True)
        old.LINK_REPORT.clear()
        if kind=='en':
            path=old.run_english(source)
        elif kind=='jp':
            old.run_japanese(source)
            code=source.rstrip('/').split('/')[-1]
            path=GENERATED / f'Vanguard Phase 16.5 - DeeDee {code}.json'
        elif kind=='vgtop':
            path=vgtop.create_tts_deck(source)
        else:
            raise ValueError('Unsupported deck format.')
        obj=json.loads(path.read_text(encoding='utf-8'))
        objects=obj.get('ObjectStates',[])
        if not objects:
            raise RuntimeError('Importer returned no TTS objects.')
        for item in objects:
            if item['Name']=='DeckCustom':
                assert item.get('ContainedObjects'), 'A deck pile is empty.'
        with lock:
            jobs[jid].update(status='ready',objects=objects, count=len(objects), title=obj.get('SaveName','Vanguard deck'))
        print('READY: You can import another deck from the TTS object.',flush=True)
    except Exception as exc:
        print('IMPORT ERROR:',type(exc).__name__,str(exc),flush=True)
        traceback.print_exc()
        with lock:
            jobs[jid].update(status='error',error=f'{type(exc).__name__}: {str(exc)}'[:600])
    finally:
        with lock:
            current_job=None
            if waiting:
                begin(*waiting.pop(0))


def begin(jid, kind, value):
    """Run one import. Call with the lock held."""
    global current_job
    current_job=jid
    threading.Thread(target=worker,args=(jid,kind,value),daemon=True).start()


def start(source):
    global current_job
    kind,value=parse_url(source)
    with lock:
        # Basic public endpoint quota: prevents accidental infinite import loops or drive-by abuse.
        now=time.monotonic()
        starts[:] = [t for t in starts if now-t < 3600]
        if len(starts) >= int(os.environ.get('VG_MAX_JOBS_PER_HOUR','30')):
            raise RuntimeError('Hourly import limit reached; try again later.')
        if current_job is not None and len(waiting) >= MAX_WAITING:
            raise RuntimeError('Too many decks are waiting. Try again in a minute.')
        jid=secrets.token_hex(8)
        starts.append(now)
        jobs[jid]={'status':'working','title':'Importing deck','objects':[], 'error':''}
        if current_job is None:
            begin(jid,kind,value)
        else:
            waiting.append((jid,kind,value))
            print(f'QUEUED ({len(waiting)} waiting): {value}',flush=True)
    return jid


class Handler(BaseHTTPRequestHandler):
    def respond(self,code,data,ctype='application/json'):
        if not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type',ctype)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Access-Control-Allow-Origin','*')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        from urllib.parse import urlsplit
        p=urlsplit(self.path)
        q=parse_qs(p.query)
        try:
            if p.path=='/health':
                return self.respond(200,{'ok':True,'message':'VG bridge running','version':'18.5-playmat'})
            if p.path=='/placeholder':
                # A stable public PNG for TTS when the actual printing has no scan.
                # Render is intentionally a text-only placeholder, not guessed art.
                code, name, kind = missing_art.parse_url(missing_art.PUBLIC_BASE + self.path)
                data = missing_art.render_png(code, name, kind)
                return self.respond(200, data, ctype='image/png')
            if p.path=='/catalogue-rotate':
                # Preserve existing TTS rotation for horizontal crest artwork.
                # Only a restricted public TCGplayer card JPEG can be fetched.
                product = catalogue.validate_rotated_url(catalogue.PUBLIC_BASE + self.path)
                data = catalogue.render_rotated_png(product)
                return self.respond(200, data, ctype='image/png')
            if p.path=='/mat':
                # A player's own playmat, for websites the public image relay refuses.
                data = playmat.render(q.get('url',[''])[0])
                return self.respond(200, data, ctype='image/jpeg')
            if p.path=='/start':
                source=q.get('url',[''])[0]
                jid=start(source)
                return self.respond(200,{'ok':True,'id':jid})
            if p.path in ('/status','/object'):
                jid=q.get('id',[''])[0]
                with lock:
                    item=jobs.get(jid)
                    if not item:
                        return self.respond(404,{'error':'Unknown import job.'})
                    status=item['status']
                    title=item.get('title','Vanguard')
                    count=item.get('count',0)
                    error=item.get('error','')
                    if p.path=='/object':
                        if status!='ready':
                            return self.respond(409,{'error':'Deck not ready.'})
                        index=int(q.get('i',['0'])[0])
                        if not (0 <= index < count):
                            return self.respond(400,{'error':'Object index out of range.'})
                        target=item['objects'][index]
                        return self.respond(200,json.dumps(target,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
                    return self.respond(200,{'status':status,'title':title,'count':count,'error':error})
            return self.respond(404,{'error':'Unknown path.'})
        except (ValueError,RuntimeError) as exc:
            return self.respond(400,{'error':str(exc)})
        except Exception as exc:
            return self.respond(500,{'error':f'{type(exc).__name__}: {exc}'})

    def log_message(self, fmt,*args):
        if self.path.startswith('/status'):
            return
        print('[TTS bridge]',fmt%args,flush=True)


def main():
    print('VANGUARD PHASE 17.2 - ENGLISH READABILITY BRIDGE',flush=True)
    print('One window runs the bridge. Paste deck URLs INSIDE Tabletop Simulator.',flush=True)
    print('Supports both DeeDee JP and Deck Log EN. Multiplayer assets are public HTTPS.',flush=True)
    print('Open TTS > Objects > Saved Objects > VG Phase 17 - Importer Object',flush=True)
    print('Keep this window open while importing; you may close it afterward.',flush=True)
    try:
        server=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError as exc:
        raise SystemExit(f'Could not use port {PORT}; another bridge instance may already be running. {exc}')
    print(f'BRIDGE READY at http://{HOST}:{PORT}/health',flush=True)
    server.serve_forever()


if __name__=='__main__':
    main()
