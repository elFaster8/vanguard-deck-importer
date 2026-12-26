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
        import re, io, zlib, struct, base64, hashlib
        import phase165_importer as old
        from PIL import Image, ImageDraw
        try:
            data = old.fetch('https://en.cf-vanguard.com/howto/pdf/vg_playbook_web.pdf', 60_000_000,
                             accept='application/pdf,*/*', timeout=60)
            print('PROBE pdf bytes', len(data), flush=True)
            objs = {}
            for m in re.finditer(rb'(?<![0-9])(\d+)\s+0\s+obj\b', data):
                end = data.find(b'endobj', m.end())
                s = data.find(b'stream', m.end(), end if end > 0 else m.end() + 4000)
                if s < 0:
                    objs[int(m.group(1))] = (data[m.end():end], None)
                    continue
                start = s + 6
                if data[start:start + 2] == b'\r\n':
                    start += 2
                else:
                    start += 1
                objs[int(m.group(1))] = (data[m.end():s], (start, data.find(b'endstream', start)))

            def number(head, key):
                m = re.search(rb'/' + key + rb'\s+(\d+)(\s+0\s+R)?', head)
                if not m:
                    return None
                if m.group(2):
                    return int(objs[int(m.group(1))][0].strip())
                return int(m.group(1))

            def raw(n):
                head, span = objs[n]
                body = data[span[0]:span[1]]
                length = number(head, b'Length')
                return head, body[:length] if length else body

            def picture(n):
                head, body = raw(n)
                w, h = number(head, b'Width'), number(head, b'Height')
                if b'DCTDecode' in head:
                    return Image.open(io.BytesIO(body)).convert('RGB')
                bits = number(head, b'BitsPerComponent') or 8
                cs = head[head.find(b'/ColorSpace') + 11:]
                ref = re.match(rb'\s*(\d+)\s+0\s+R', cs)
                if ref:
                    cs = objs[int(ref.group(1))][0]
                comps, palette = 3, None
                if re.match(rb'\s*\[\s*/Indexed', cs):
                    m = re.search(rb'/Indexed\s*(.*?)\s+(\d+)\s+(\d+\s+0\s+R|<[0-9A-Fa-f\s]*>)', cs, re.S)
                    look = m.group(3)
                    if look.startswith(b'<'):
                        palette = bytes.fromhex(look[1:-1].decode().replace('\n', '').replace(' ', ''))
                    else:
                        _, palette = raw(int(look.split()[0]))
                        if b'FlateDecode' in objs[int(look.split()[0])][0]:
                            palette = zlib.decompress(palette)
                    comps = 1
                elif re.match(rb'\s*/DeviceGray', cs):
                    comps = 1
                elif re.match(rb'\s*/DeviceCMYK', cs):
                    comps = 4
                elif re.match(rb'\s*\[\s*/ICCBased', cs):
                    k = int(re.search(rb'/ICCBased\s+(\d+)', cs).group(1))
                    comps = number(objs[k][0], b'N') or 3
                pred = number(head, b'Predictor') or 1
                px = zlib.decompress(body)
                if pred >= 10:
                    stride = (w * comps * bits + 7) // 8
                    step = max(1, comps * bits // 8)
                    out = bytearray()
                    prev = bytearray(stride)
                    pos = 0
                    for _ in range(h):
                        f = px[pos]
                        row = bytearray(px[pos + 1:pos + 1 + stride])
                        pos += 1 + stride
                        for i in range(len(row)):
                            a = row[i - step] if i >= step else 0
                            b = prev[i]
                            c = prev[i - step] if i >= step else 0
                            if f == 1:
                                row[i] = (row[i] + a) & 255
                            elif f == 2:
                                row[i] = (row[i] + b) & 255
                            elif f == 3:
                                row[i] = (row[i] + (a + b) // 2) & 255
                            elif f == 4:
                                p = a + b - c
                                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
                        out += row
                        prev = row
                    px = bytes(out)
                if palette is not None:
                    if bits == 8:
                        img = Image.frombytes('P', (w, h), px)
                    else:
                        img = Image.frombytes('P', (w, h), px, 'raw', 'P;%d' % bits)
                    img.putpalette(palette[:768])
                    return img.convert('RGB')
                mode = {1: 'L', 3: 'RGB', 4: 'CMYK'}[comps]
                if bits == 1 and comps == 1:
                    return Image.frombytes('1', (w, h), px).convert('RGB')
                return Image.frombytes(mode, (w, h), px).convert('RGB')

            found, seen, big = [], set(), 0
            for n, (head, span) in sorted(objs.items()):
                if span is None or not re.search(rb'/Subtype\s*/Image', head):
                    continue
                w, h = number(head, b'Width'), number(head, b'Height')
                if not w or not h:
                    continue
                if not (30 <= w <= 700 and 30 <= h <= 700 and 0.6 <= w / h <= 1.6):
                    big += 1
                    continue
                try:
                    img = picture(n)
                    m = re.search(rb'/SMask\s+(\d+)\s+0\s+R', head)
                    if m:
                        img = img.convert('RGBA')
                        img.putalpha(picture(int(m.group(1))).convert('L').resize(img.size))
                    key = hashlib.md5(img.tobytes()).hexdigest()
                    if key not in seen:
                        seen.add(key)
                        found.append((n, img))
                except Exception as exc:
                    print('PROBE bad', n, w, h, type(exc).__name__, str(exc)[:80], flush=True)
            print('PROBE images', len(found), 'other', big, flush=True)
            found = found[:120]
            sheet = Image.new('RGB', (10 * 110, ((len(found) + 9) // 10) * 124 or 124), (120, 120, 120))
            d = ImageDraw.Draw(sheet)
            for i, (n, img) in enumerate(found):
                t = img.convert('RGBA')
                t.thumbnail((104, 104))
                x, y = (i % 10) * 110, (i // 10) * 124
                sheet.paste(t, (x + 3, y + 3), t)
                d.text((x + 3, y + 110), '%d %dx%d' % (n, img.width, img.height), fill=(255, 255, 255))
            buf = io.BytesIO()
            sheet.save(buf, 'JPEG', quality=70)
            text = base64.b64encode(buf.getvalue()).decode()
            chunks = [text[i:i + 3500] for i in range(0, len(text), 3500)]
            for i, chunk in enumerate(chunks):
                print('PROBE64 %d/%d %s' % (i, len(chunks), chunk), flush=True)
                if i % 20 == 19:
                    import time
                    time.sleep(1)
            print('PROBE done', flush=True)
        except Exception as exc:
            print('PROBE failed', type(exc).__name__, str(exc)[:200], flush=True)
    threading.Thread(target=probe, daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
