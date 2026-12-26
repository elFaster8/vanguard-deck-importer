"""Run from the repo root:  python3 -m unittest discover -s tests -p 'test_*.py'

No internet is used: names are looked up in a made-up table and downloads are faked.
"""
import io
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

import phase17_bridge
import playmat


def picture(kind, mode='RGB', size=(1920, 1080), colour=(200, 40, 40)):
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, kind)
    return out.getvalue()


def lookup(address):
    def fake(host, port, **kwargs):
        return [(None, None, None, None, (address, port))]
    return fake


class Playmat(unittest.TestCase):
    def setUp(self):
        playmat._recent.clear()

    def open(self, data):
        return Image.open(io.BytesIO(data))

    def test_common_formats_become_a_mat_sized_jpeg(self):
        for kind in ('WEBP', 'PNG', 'JPEG', 'GIF'):
            mat = self.open(playmat.convert(picture(kind)))
            self.assertEqual((mat.format, mat.size), ('JPEG', (2400, 1400)), kind)

    def test_see_through_parts_get_the_dark_backdrop(self):
        mat = self.open(playmat.convert(picture('PNG', 'RGBA', colour=(255, 255, 255, 0))))
        self.assertLess(max(mat.getpixel((10, 10))), 60)

    def test_a_web_page_is_refused_in_plain_words(self):
        with self.assertRaisesRegex(ValueError, 'not a picture'):
            playmat.convert(b'<!doctype html><title>page</title>')

    def test_huge_pictures_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'too big'):
            playmat.convert(picture('PNG', 'L', (7000, 5000), 0))

    def test_private_and_odd_addresses_are_refused(self):
        for address in ('127.0.0.1', '10.0.0.5', '169.254.169.254', '192.168.1.1', '::1'):
            with mock.patch('socket.getaddrinfo', lookup(address)):
                with self.assertRaisesRegex(ValueError, 'not a public'):
                    playmat.check_address('https://example.com/a.png')
        for link in ('file:///etc/passwd', 'ftp://example.com/a', 'https://example.com:8080/a', 'a.png'):
            with self.assertRaisesRegex(ValueError, 'not a web link'):
                playmat.check_address(link)
        with mock.patch('socket.getaddrinfo', lookup('93.184.216.34')):
            playmat.check_address('https://example.com/a.png')

    def test_google_result_links_are_opened_up(self):
        inside = 'https://site.example/big.webp'
        link = 'https://www.google.com/imgres?imgurl=' + quote(inside, safe='') + '&tbnid=x'
        self.assertEqual(playmat.unwrap(link), inside)
        self.assertEqual(playmat.unwrap('https://google.co.uk/url?url=' + quote(inside, safe='')), inside)
        self.assertEqual(playmat.unwrap(inside), inside)

    def test_server_sends_the_mat_and_explains_refusals(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), phase17_bridge.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}/mat?url='
        try:
            with mock.patch.object(phase17_bridge.Handler, 'log_message', lambda *a: None):
                with mock.patch.object(playmat, 'download', lambda link: picture('WEBP')):
                    with urlopen(base + quote('https://site.example/a.webp', safe='')) as reply:
                        self.assertEqual(reply.headers['Content-Type'], 'image/jpeg')
                        self.assertEqual(self.open(reply.read()).size, (2400, 1400))
                def refuse(link):
                    raise ValueError('That website will not let the picture be downloaded (error 403).')
                with mock.patch.object(playmat, 'download', refuse):
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(base + quote('https://site.example/b.webp', safe=''))
                    self.assertEqual(caught.exception.code, 400)
                    self.assertIn(b'error 403', caught.exception.read())
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
