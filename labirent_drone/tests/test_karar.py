import json
import socket
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import karar as K  # noqa: E402


class SahteOllama:
    """127.0.0.1 üzerinde /api/chat'e sabit cevap veren küçük sunucu."""

    def __init__(self):
        self.icerik = '{"gerekce": "tamam", "yon": "KUZEY"}'
        self.durum = 200
        self.bekleme = 0.0
        self.istekler = []
        sahte = self

        class Isleyici(BaseHTTPRequestHandler):
            def do_POST(self):
                uzunluk = int(self.headers.get('Content-Length', 0))
                sahte.istekler.append((self.path, json.loads(self.rfile.read(uzunluk).decode('utf-8'))))
                time.sleep(sahte.bekleme)
                govde = json.dumps({'message': {'role': 'assistant', 'content': sahte.icerik},
                                    'done': True}).encode('utf-8')
                self.send_response(sahte.durum)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(govde)))
                self.end_headers()
                self.wfile.write(govde)

            def log_message(self, *args):
                pass

        self.sunucu = ThreadingHTTPServer(('127.0.0.1', 0), Isleyici)
        self.url = f'http://127.0.0.1:{self.sunucu.server_address[1]}'
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()

    def kapat(self):
        self.sunucu.shutdown()
        self.sunucu.server_close()


def bos_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


DURUM = {
    'hucre': (2, 3), 'n': 5, 'ziyaret_sayisi': 7,
    'secenekler': [
        {'yon': 'D', 'komsu_ziyaret': 0, 'koridor_m': 1.2, 'dis_duvar': 2},
        {'yon': 'G', 'komsu_ziyaret': 1, 'koridor_m': 0.6, 'dis_duvar': 3},
    ],
    'son_hamleler': ['K', 'K', 'D'],
}


class TestIstem(unittest.TestCase):
    def test_sistem_mesaji(self):
        m = K.sistem_mesaji(5)
        self.assertIn('5x5', m)
        self.assertIn('JSON', m)

    def test_kullanici_mesaji_yalniz_izinli_yonler(self):
        m = K.kullanici_mesaji(DURUM)
        self.assertIn('DOGU', m)
        self.assertIn('GUNEY', m)
        self.assertNotIn('- KUZEY', m)
        self.assertNotIn('- BATI', m)
        self.assertIn('hiç gidilmedi', m)
        self.assertIn('1 kez gidildi', m)
        self.assertIn('(2,3)', m)
        self.assertIn('7/25', m)
        self.assertIn('KUZEY, KUZEY, DOGU', m)


class TestOllamaIstemcisi(unittest.TestCase):
    def setUp(self):
        self.sahte = SahteOllama()
        self.istemci = K.OllamaIstemcisi('deneme-model', url=self.sahte.url, zaman_asimi=2.0)

    def tearDown(self):
        self.sahte.kapat()

    def test_istek_govdesi_seceneklerle_sinirli(self):
        self.istemci.karar_ver('sistem', 'kullanıcı', ['K', 'D'])
        yol, govde = self.sahte.istekler[0]
        self.assertEqual(yol, '/api/chat')
        self.assertEqual(govde['model'], 'deneme-model')
        self.assertIs(govde['stream'], False)
        self.assertEqual(govde['format']['properties']['yon']['enum'], ['KUZEY', 'DOGU'])
        self.assertEqual([m['role'] for m in govde['messages']], ['system', 'user'])
        self.assertEqual(govde['messages'][1]['content'], 'kullanıcı')

    def test_gecerli_cevap_ve_turkce_gerekce(self):
        self.sahte.icerik = '{"gerekce": "Doğu koridoru hiç gezilmedi, şimdi oraya.", "yon": "DOGU"}'
        c = self.istemci.karar_ver('s', 'k', ['K', 'D'])
        self.assertEqual(c.yon, 'D')
        self.assertEqual(c.gerekce, 'Doğu koridoru hiç gezilmedi, şimdi oraya.')
        self.assertGreaterEqual(c.sure, 0)

    def test_dusunce_etiketi_temizlenir(self):
        self.sahte.icerik = '<think>uzun uzun düşündüm {"yon": "DOGU"}</think>\n{"gerekce": "kısa", "yon": "KUZEY"}'
        self.assertEqual(self.istemci.karar_ver('s', 'k', ['K', 'D']).yon, 'K')

    def test_json_olmayan_cevap_hata(self):
        self.sahte.icerik = 'Doğuya gidelim.'
        with self.assertRaises(K.LLMHatasi):
            self.istemci.karar_ver('s', 'k', ['K', 'D'])

    def test_izinsiz_yon_hata(self):
        self.sahte.icerik = '{"gerekce": "x", "yon": "BATI"}'
        with self.assertRaises(K.LLMHatasi):
            self.istemci.karar_ver('s', 'k', ['K', 'D'])

    def test_http_hatasi(self):
        self.sahte.durum = 500
        with self.assertRaises(K.LLMHatasi):
            self.istemci.karar_ver('s', 'k', ['K', 'D'])

    def test_zaman_asimi(self):
        self.sahte.bekleme = 2.0
        istemci = K.OllamaIstemcisi('m', url=self.sahte.url, zaman_asimi=0.5)
        t0 = time.monotonic()
        with self.assertRaises(K.LLMHatasi):
            istemci.karar_ver('s', 'k', ['K', 'D'])
        self.assertLess(time.monotonic() - t0, 1.5)

    def test_isit(self):
        self.assertGreaterEqual(self.istemci.isit(), 0.0)
        self.assertEqual(self.sahte.istekler[0][1]['model'], 'deneme-model')

    def test_kapali_porta_hizli_hata(self):
        istemci = K.OllamaIstemcisi('m', url=f'http://127.0.0.1:{bos_port()}', zaman_asimi=5.0)
        t0 = time.monotonic()
        with self.assertRaises(K.LLMHatasi):
            istemci.karar_ver('s', 'k', ['K'])
        self.assertLess(time.monotonic() - t0, 4.0)  # Windows kapalı porta ~2 sn'de hata verir


class SabitVerici:
    def __init__(self, yon='D', bekleme=0.0, hata=None):
        self.yon, self.bekleme, self.hata = yon, bekleme, hata

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        time.sleep(self.bekleme)
        if self.hata:
            raise self.hata
        return K.LLMCevabi(self.yon, 'gerekçe', self.bekleme, '')


def bekle(arka, sinir=3.0):
    t0 = time.monotonic()
    while time.monotonic() - t0 < sinir:
        s = arka.sonuc()
        if s is not None:
            return s
        time.sleep(0.01)
    raise AssertionError('sonuç gelmedi')


class TestArkaPlanKarar(unittest.TestCase):
    def test_hizli_cevap_llm(self):
        tur, cevap, sebep = bekle(K.ArkaPlanKarar(SabitVerici('D'), 's', 'k', ['K', 'D'], None, 1.0))
        self.assertEqual((tur, cevap.yon, sebep), ('llm', 'D', ''))

    def test_gec_cevapta_sinirda_yedek(self):
        arka = K.ArkaPlanKarar(SabitVerici('D', bekleme=1.0), 's', 'k', ['K', 'D'], None, 0.2)
        self.assertIsNone(arka.sonuc())
        t0 = time.monotonic()
        tur, cevap, sebep = bekle(arka)
        self.assertEqual((tur, cevap), ('yedek', None))
        self.assertIn('0.2', sebep)
        self.assertLess(time.monotonic() - t0, 0.6)

    def test_hata_yedek(self):
        tur, cevap, sebep = bekle(K.ArkaPlanKarar(SabitVerici(hata=K.LLMHatasi('bağlantı yok')),
                                                  's', 'k', ['K'], None, 1.0))
        self.assertEqual((tur, cevap), ('yedek', None))
        self.assertIn('bağlantı yok', sebep)

    def test_izinsiz_yon_yedek(self):
        tur, _, _ = bekle(K.ArkaPlanKarar(SabitVerici('B'), 's', 'k', ['K', 'D'], None, 1.0))
        self.assertEqual(tur, 'yedek')


class TestSahteLLM(unittest.TestCase):
    def test_gidilmemis_komsuyu_secer(self):
        c = K.SahteLLM(gecikme=0).karar_ver('s', 'k', ['D', 'G'], DURUM)
        self.assertEqual(c.yon, 'D')
        self.assertTrue(c.gerekce)

    def test_hep_izinli_doner(self):
        for seed in range(20):
            c = K.SahteLLM(gecikme=0, seed=seed).karar_ver('s', 'k', ['K', 'B'], {'secenekler': []})
            self.assertIn(c.yon, ['K', 'B'])


if __name__ == '__main__':
    unittest.main()
