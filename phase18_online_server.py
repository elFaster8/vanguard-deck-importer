"""Render entry point for the proven Phase 17.2 Vanguard importer.

TTS communicates with the same /health, /start, /status, and /object API.
Single Python process intentionally keeps import job state in memory.
Note: this is a small-group beta, not a hardened public SaaS.
"""
import os
import phase17_bridge as bridge



def _probe_generic_card_sources():
    """One-time read-only investigation of exact-number card image catalogues."""
    import phase165_importer as core
    import re
    from html import unescape
    from urllib.parse import urljoin
    from html.parser import HTMLParser
    class MediaExtractor(HTMLParser):
        def __init__(self):
            super().__init__()
            self.images=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=="meta" and a.get("property") in ("og:image","og:image:secure_url","twitter:image"):
                self.images.append(("meta",a.get("content",""),a.get("property","")))
            elif tag=="img":
                self.images.append(("img",a.get("src") or a.get("data-src") or "",a.get("alt") or ""))
            elif tag=="link" and a.get("rel") == "preload" and a.get("as") == "image":
                self.images.append(("preload",a.get("href",""),""))
    sites={
      "sleeve":"https://sleevu.app/games/cardfight-vanguard/parallactic-dawn/the-gourmet-of-kamurocho-dz-bt16-ex43en",
      "releases":"https://tcgreleases.com/cards/dz-bt16-parallactic-dawn/the-gourmet-of-kamurocho-dz-bt16-ex43en/",
      "contender":"https://tcgcontender.com/vanguard/cards/The%20Gourmet%20of%20Kamurocho",
      "perfectsphere":"https://www.perfectspheregames.com/products/the-gourmet-of-kamurocho-dz-bt16-dz-bt16-ex43en",
      "darkwater":"https://darkwatergames.com/products/the-gourmet-of-kamurocho-dz-bt16-dz-bt16-ex43en",
      "official":"https://en.cf-vanguard.com/cardlist/?cardno=DZ-BT16%2FEX43EN",
      "ideal":"https://www.ideal808.com/Products/472243/16/24795/Goro-Majima",
    }
    for label,url in sites.items():
        try:
            data=core.fetch(url,limit=2_000_000,accept="text/html,*/*;q=0.8",timeout=13)
            html=data.decode("utf-8","replace")
            parser=MediaExtractor()
            parser.feed(html)
            media=[(tag,urljoin(url,path)[:200],alt[:110])
                  for tag,path,alt in parser.images
                  if path and any(k in (path+" "+alt).lower() for k in
                      ["gourmet","kamurocho","ex43","dzbt16","dz-bt16","card","og:image","product","large"])]
            print("GENERIC-SOURCE",label,"bytes",len(data),
                  "codes",html.upper().count("DZ-BT16/EX43EN"),
                  "images",len(parser.images),"candidates",repr(media[:5])[:1150],flush=True)
        except Exception as exc:
            print("GENERIC-SOURCE-FAIL",label,type(exc).__name__,str(exc)[:140],flush=True)

def _probe_catalogue_printings():
    import phase165_importer as core
    import io,re
    from html.parser import HTMLParser
    from urllib.parse import urljoin
    from PIL import Image,ImageStat
    class Images(HTMLParser):
        def __init__(self):
            super().__init__()
            self.images=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=="img" and a.get("src") and a.get("alt"):
                self.images.append((a["src"],a["alt"]))
    examples=[
      ("DZ-BT16/EX43EN","The Gourmet of Kamurocho"),
      ("DZ-BT16/EX35EN","Morning Glory: A Precious Place"),
      ("DZ-BT16/EX04EN","Goro Majima"),
      ("DZ-BT16/EX37EN","The Dragon of Dojima, Kazuma Kiryu"),
      ("DZ-BT16/EX32EN","Eldest Daughter of Morning Glory, Haruka Sawamura"),
    ]
    for code,name in examples:
        slug=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")
        url="https://sleevu.app/games/cardfight-vanguard/parallactic-dawn/"+slug+"-"+code.replace("/","-").lower()
        try:
            data=core.fetch(url,1_000_000,accept="text/html,*/*;q=0.8",timeout=16)
            raw=data.decode("utf-8","replace")
            p=Images();p.feed(raw)
            eligible=[(urljoin(url,path),alt) for path,alt in p.images if name.casefold() in alt.casefold() and code.casefold() in alt.casefold()]
            print("SLEEVU-PRINTING",code,"page_bytes",len(data),"code_present",code in raw,
                  "name_present",name in raw,"matches",repr(eligible)[:320],flush=True)
            if not eligible:
                continue
            image_url=eligible[0][0]
            raw_image=core.fetch(image_url,6_000_000,accept="image/jpeg,image/png,image/*,*/*",timeout=18)
            with Image.open(io.BytesIO(raw_image)) as im:
                im.load(); rgb=im.convert("RGB")
                corners=[rgb.getpixel(pos) for pos in [(2,2),(rgb.width-3,2),(2,rgb.height-3),(rgb.width-3,rgb.height-3)]]
                print("SLEEVU-IMAGE",code,"format",im.format,"size",im.size,
                      "bytes",len(raw_image),"corners",corners,flush=True)
        except Exception as exc:
            print("SLEEVU-FAIL",code,type(exc).__name__,str(exc)[:200],flush=True)

def main():
    host = '0.0.0.0'  # Render must bind to all interfaces.
    port = int(os.environ.get('PORT', '10000'))
    print(f'VG Phase 18 online API listening on {host}:{port}', flush=True)
    print('GET /health to check it is online.', flush=True)
    server = bridge.ThreadingHTTPServer((host, port), bridge.Handler)
    import threading
    threading.Thread(target=_probe_catalogue_printings,daemon=True).start()
    server.serve_forever()

if __name__ == '__main__':
    main()
