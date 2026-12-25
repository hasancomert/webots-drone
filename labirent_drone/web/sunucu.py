"""Siteyi bu bilgisayarda açar: http://127.0.0.1:8000

Dil modeli (LLM) modu için gerekli. Tarayıcı, sayfa localhost'tan açılınca bilgisayardaki Ollama'ya
bağlanabilir; Ollama başka adreslerden (claude.ai, github.io, dosyadan açılan sayfa) gelen isteklere
varsayılan olarak izin vermez.

Kullanım:  python sunucu.py [--port 8000] [--tarayici-acma]
Kapatmak:  Ctrl+C
"""
import argparse
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
# Windows'ta Python, dosya türünü kayıt defterinden okuyabilir ve .js için text/plain verebilir;
# tarayıcı ES modülünü o türle yüklemez. Sitenin dosya türleri burada sabitlenir.
TURLER = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
    '.ico': 'image/x-icon',
}


class Isleyici(http.server.SimpleHTTPRequestHandler):
    def guess_type(self, path):
        return TURLER.get(Path(str(path)).suffix.lower()) or super().guess_type(path)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')  # kod değişince eski sürüm kalmasın
        super().end_headers()

    def log_message(self, bicim, *argumanlar):
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description='Labirent drone sitesini localhost\'ta açar.')
    ap.add_argument('--port', type=int, default=8000)
    ap.add_argument('--tarayici-acma', action='store_true', help='tarayıcıyı kendiliğinden açma')
    a = ap.parse_args(argv)
    try:
        sunucu = http.server.ThreadingHTTPServer(('127.0.0.1', a.port), functools.partial(Isleyici, directory=str(KLASOR)))
    except OSError as e:
        print(f'{a.port} numaralı kapı açılamadı ({e}). Başka bir kapı dene: python sunucu.py --port {a.port + 1}')
        return 1
    adres = f'http://127.0.0.1:{a.port}/'
    print(f'Site açık: {adres}  (kapatmak için Ctrl+C)', flush=True)
    if not a.tarayici_acma:
        webbrowser.open(adres)
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
