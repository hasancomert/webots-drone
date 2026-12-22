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
        self.ek = {}
        self.istekler = []
        sahte = self

        class Isleyici(BaseHTTPRequestHandler):
            def do_POST(self):
                uzunluk = int(self.headers.get('Content-Length', 0))
                sahte.istekler.append((self.path, json.loads(self.rfile.read(uzunluk).decode('utf-8'))))
                time.sleep(sahte.bekleme)
                govde = json.dumps(dict({'message': {'role': 'assistant', 'content': sahte.icerik},
                                         'done': True}, **sahte.ek)).encode('utf-8')
                try:
                    self.send_response(sahte.durum)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(govde)))
                    self.end_headers()
                    self.wfile.write(govde)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # süre sınırı testlerinde istemci cevabı beklemeden bağlantıyı kapatır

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
        {'yon': 'D', 'komsu_ziyaret': 0, 'koridor_m': 1.2, 'dis_duvar': 2,
         'cikis': False, 'gecis': 0, 'geldigi': False, 'kesif': 1, 'bilinen_cikis': None},
        {'yon': 'G', 'komsu_ziyaret': 1, 'koridor_m': 0.6, 'dis_duvar': 3,
         'cikis': False, 'gecis': 1, 'geldigi': True, 'kesif': None, 'bilinen_cikis': None},
    ],
    'son_hamleler': ['K', 'K', 'D'],
}


class TestIstem(unittest.TestCase):
    def test_sistem_mesaji(self):
        m = K.sistem_mesaji(5)
        self.assertIn('5x5', m)
        self.assertIn('JSON', m)
        self.assertIn('ÇIKIŞ', m)
        self.assertIn('keşfedilmemiş', m)  # haritadan gelen bilgi anlatılır
        for etiket in ('ÇIKIŞ =', 'YENİ =', 'GEZİLDİ =', 'GEREKSİZ ='):  # etiketler tanımlanır
            self.assertIn(etiket, m)
        self.assertNotIn('Trémaux', m)  # istem algoritma kuralı vermez, kararı model verir
        self.assertNotIn('koridor', m)  # koridor uzunluğu artık istemde yok (sensör gürültüsü)

    def test_kullanici_mesaji_yalniz_izinli_yonler(self):
        m = K.kullanici_mesaji(DURUM)
        self.assertIn('DOGU', m)
        self.assertIn('GUNEY', m)
        self.assertNotIn('- KUZEY', m)
        self.assertNotIn('- BATI', m)
        self.assertIn('- DOGU: YENİ: hiç gidilmemiş hücre', m)
        self.assertIn('- GUNEY: GEREKSİZ (geldiğin yön): 1 kez gidildi, '
                      'o tarafta keşfedilmemiş yer kalmadı', m)
        # 3B modelle denendi: bu bilgiler kararı iyileştirmedi, istemden çıkarıldı
        for gurultu in ('koridor', 'geçitten', 'dış duvar', 'Son hamleler'):
            self.assertNotIn(gurultu, m)
        self.assertIn('(2,3)', m)
        self.assertIn('7/25', m)

    def test_kullanici_mesaji_cikisi_belirtir(self):
        d = dict(DURUM, secenekler=[dict(DURUM['secenekler'][0], cikis=True)])
        self.assertIn('- DOGU: ÇIKIŞ', K.kullanici_mesaji(d))


class TestCevapBicimi(unittest.TestCase):
    """Varsayılan: model yalnız yönü yazar (hızlı). Gerekçe isteğe bağlı (LABIRENT_GEREKCE=1)."""

    def test_varsayilan_istem_once_hedef_sonra_yon_ister(self):
        m = K.sistem_mesaji(5)
        self.assertIn('{"hedef": "...", "yon": "..."}', m)
        self.assertNotIn('gerekce', m)

    def test_gerekceli_istem_kopyalanacak_talimat_icermez(self):
        m = K.sistem_mesaji(5, gerekce=True)
        self.assertIn('{"hedef": "...", "yon": "...", "gerekce": "..."}', m)
        self.assertIn('Türkçe', m)
        self.assertNotIn('12 kelimelik', m)  # küçük model bu talimatı gerekçe diye kopyalıyordu

    def test_varsayilan_semada_once_hedef_etiketi_sonra_yon(self):
        # model önce gitmek istediği yerin türünü yazınca ilk seçeneği alma alışkanlığı azaldı
        f = K.OllamaIstemcisi('m').istek_govdesi('s', 'k', ['K', 'G'])['format']
        self.assertEqual(list(f['properties']), ['hedef', 'yon'])
        self.assertEqual(f['properties']['hedef']['enum'], ['ÇIKIŞ', 'YENİ', 'GEZİLDİ', 'GEREKSİZ'])
        self.assertEqual(f['properties']['yon']['enum'], ['KUZEY', 'GUNEY'])
        self.assertEqual(f['required'], ['hedef', 'yon'])

    def test_hedef_yalniz_hucredeki_etiketlerden(self):
        # bütün etiketler açıkken model, YENİ yön yokken hedefe "YENİ" yazıp çıkmaza dönüyordu
        f = K.OllamaIstemcisi('m').istek_govdesi('s', 'k', ['K', 'G'], ['GEZİLDİ', 'GEREKSİZ'])['format']
        self.assertEqual(f['properties']['hedef']['enum'], ['GEZİLDİ', 'GEREKSİZ'])

    def test_hucre_etiketleri(self):
        self.assertIsNone(K.hucre_etiketleri(None))
        durum = {'secenekler': [
            {'yon': 'K', 'cikis': False, 'komsu_ziyaret': 1, 'kesif': None, 'bilinen_cikis': None},
            {'yon': 'D', 'cikis': False, 'komsu_ziyaret': 0, 'kesif': 1, 'bilinen_cikis': None},
            {'yon': 'G', 'cikis': False, 'komsu_ziyaret': 2, 'kesif': 3, 'bilinen_cikis': None}]}
        self.assertEqual(K.hucre_etiketleri(durum), ['YENİ', 'GEZİLDİ', 'GEREKSİZ'])

    def test_gerekceli_semada_gerekce_sonda_ve_uzunluk_siniri(self):
        f = K.OllamaIstemcisi('m', gerekce=True).istek_govdesi('s', 'k', ['K'])['format']
        self.assertEqual(list(f['properties']), ['hedef', 'yon', 'gerekce'])
        self.assertEqual(f['properties']['gerekce']['maxLength'], 100)  # JSON yarıda kesilmesin
        self.assertEqual(f['required'], ['hedef', 'yon', 'gerekce'])

    def test_hedefli_cevap_gecerli(self):
        c = K.cevabi_coz('{"hedef": "YENİ", "yon": "GUNEY"}', ['K', 'G'], 1.0)
        self.assertEqual((c.yon, c.gerekce), ('G', ''))

    def test_etiket(self):
        s = DURUM['secenekler']
        self.assertEqual(K.etiket(s[0]), 'YENİ')
        self.assertEqual(K.etiket(s[1]), 'GEREKSİZ')
        self.assertEqual(K.etiket(dict(s[1], kesif=3)), 'GEZİLDİ')
        self.assertEqual(K.etiket(dict(s[0], cikis=True)), 'ÇIKIŞ')
        # keşfedilecek yer kalmasa da o yoldan bilinen bir çıkışa gidiliyorsa gereksiz değildir
        bilinen = dict(s[1], bilinen_cikis=3)
        self.assertEqual(K.etiket(bilinen), 'GEZİLDİ')
        self.assertEqual(K.secenek_bilgisi(bilinen),
                         'GEZİLDİ (geldiğin yön): 1 kez gidildi, o yoldan bilinen çıkışa 3 hamle')
        self.assertEqual(K.secenek_ozeti(bilinen), 'GEZİLDİ · 1 kez gidildi (geldiği yön) · çıkışa 3 hamle')

    def test_etiket_cikis_kelimesine_benzemez(self):
        # qwen2.5:3b "ÇIKMAZ"ı "ÇIKIŞ"la karıştırdı: hedefe ÇIKIŞ yazıp ÇIKMAZ yönüne gitti
        for e in K.ETIKETLER[1:]:
            self.assertFalse(e.startswith('ÇIK'), e)

    def test_istemci_ve_sahte_gerekce_bayragi(self):
        self.assertFalse(K.OllamaIstemcisi('m').gerekce)
        self.assertTrue(K.OllamaIstemcisi('m', gerekce=True).gerekce)
        self.assertTrue(K.SahteLLM().gerekce)

    def test_yalniz_yon_cevabi_gecerli(self):
        c = K.cevabi_coz('{"yon": "GUNEY"}', ['K', 'G'], 1.0)
        self.assertEqual((c.yon, c.gerekce), ('G', ''))

    def test_kesif_ve_bilinen_cikis_bilgisi(self):
        s = {'yon': 'B', 'komsu_ziyaret': 2, 'kesif': 3, 'bilinen_cikis': 4, 'dis_duvar': 1,
             'cikis': False, 'geldigi': False, 'gecis': 2, 'koridor_m': 0.9}
        self.assertEqual(K.secenek_bilgisi(s),
                         'GEZİLDİ: 2 kez gidildi, o yoldan 3 hamlede keşfedilmemiş bir yere varılır, '
                         'o yoldan bilinen çıkışa 4 hamle')
        self.assertEqual(K.secenek_ozeti(s), 'GEZİLDİ · 2 kez gidildi · yeni yere 3 hamle · çıkışa 4 hamle')

    def test_secenek_ozeti_ekrana_sigar(self):
        # ekranda 52 karakterlik iki satır var: modelin gördüğü bilgi kısa biçimde gösterilir
        self.assertEqual(K.secenek_ozeti(DURUM['secenekler'][0]), 'YENİ · hiç gidilmedi')
        self.assertEqual(K.secenek_ozeti(DURUM['secenekler'][1]),
                         'GEREKSİZ · 1 kez gidildi (geldiği yön) · keşfedilecek yer yok')
        self.assertEqual(K.secenek_ozeti(dict(DURUM['secenekler'][0], cikis=True)), 'bu yön ÇIKIŞ')

    def test_secenek_bilgisi_istemle_ayni(self):
        s = DURUM['secenekler'][0]
        self.assertIn(f"- DOGU: {K.secenek_bilgisi(s)}", K.kullanici_mesaji(DURUM))
        self.assertEqual(K.secenek_bilgisi(dict(s, cikis=True)), 'ÇIKIŞ: bu taraf labirentin dışına açılıyor')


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
        self.assertEqual(govde['options']['seed'], 0)  # aynı durumda aynı karar: tekrar üretilebilir
        self.assertEqual(govde['options']['temperature'], 0.0)  # farklı makinelerde de en olası cevap

    def test_durumdan_hedef_etiketleri_gonderilir(self):
        durum = {'secenekler': [
            {'yon': 'K', 'cikis': False, 'komsu_ziyaret': 1, 'kesif': None, 'bilinen_cikis': None},
            {'yon': 'D', 'cikis': False, 'komsu_ziyaret': 1, 'kesif': 4, 'bilinen_cikis': None}]}
        self.istemci.karar_ver('sistem', 'kullanıcı', ['K', 'D'], durum)
        govde = self.sahte.istekler[0][1]
        self.assertEqual(govde['format']['properties']['hedef']['enum'], ['GEZİLDİ', 'GEREKSİZ'])

    def test_gecerli_cevap_ve_turkce_gerekce(self):
        self.sahte.icerik = '{"gerekce": "Doğu koridoru hiç gezilmedi, şimdi oraya.", "yon": "DOGU"}'
        c = self.istemci.karar_ver('s', 'k', ['K', 'D'])
        self.assertEqual(c.yon, 'D')
        self.assertEqual(c.gerekce, 'Doğu koridoru hiç gezilmedi, şimdi oraya.')
        self.assertGreaterEqual(c.sure, 0)

    def test_cevap_sayaclari_kaydedilir(self):
        self.sahte.ek = {'eval_count': 31, 'prompt_eval_count': 412, 'eval_duration': 2_000_000_000}
        c = self.istemci.karar_ver('s', 'k', ['K', 'D'])
        self.assertEqual(c.sayac, {'eval_count': 31, 'prompt_eval_count': 412, 'eval_duration': 2_000_000_000})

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

    def test_isit_kisa_karar_sinirina_takilmaz(self):
        # model ilk yüklemede uzun sürebilir; ısınma karar sınırıyla değil kendi sınırıyla bekler
        self.sahte.bekleme = 0.6
        istemci = K.OllamaIstemcisi('m', url=self.sahte.url, zaman_asimi=0.2)
        self.assertGreaterEqual(istemci.isit(), 0.5)
        with self.assertRaises(K.LLMHatasi):
            istemci.karar_ver('s', 'k', ['K'])

    def test_cekirdek_sayisi_istekte_ve_isinmada(self):
        # Webots aynı CPU'da bir çekirdeği meşgul ederken Ollama'nın hepsini istemesi kararı
        # ~30 kat yavaşlatıyordu; ısınma da aynı sayıyı göndermeli, yoksa Ollama modeli yeniden yükler
        istemci = K.OllamaIstemcisi('m', url=self.sahte.url, zaman_asimi=2.0, cekirdek=3)
        istemci.isit()
        istemci.karar_ver('s', 'k', ['K'])
        self.assertEqual([g['options']['num_thread'] for _, g in self.sahte.istekler], [3, 3])

    def test_cekirdek_verilmezse_ollama_secer(self):
        self.istemci.isit()
        self.istemci.karar_ver('s', 'k', ['K'])
        self.assertTrue(all('num_thread' not in g['options'] for _, g in self.sahte.istekler))

    def test_istemci_olustur_http_siniri_karar_sinirina_bagli(self):
        # süre sınırı aşılıp yedeğe geçilince bırakılan istek 1 sn sonra kapanır; Ollama onu
        # bitirmeye uğraşıp sonraki kararları kuyrukta bekletmez
        i = K.istemci_olustur('m', 'http://x', sure=10.0, gerekce=True, cekirdek=3)
        self.assertEqual((i.model, i.url, i.zaman_asimi, i.gerekce, i.cekirdek), ('m', 'http://x', 11.0, True, 3))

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

    def test_bekle_cevap_gelince_hemen_doner(self):
        arka = K.ArkaPlanKarar(SabitVerici('D', bekleme=0.05), 's', 'kullanıcı', ['K', 'D'], None, 2.0)
        t0 = time.monotonic()
        arka.bekle()
        self.assertLess(time.monotonic() - t0, 1.0)
        self.assertEqual(arka.sonuc()[0], 'llm')
        self.assertEqual(arka.kullanici, 'kullanıcı')

    def test_bekle_sure_sinirinda_doner_ve_yedege_duser(self):
        arka = K.ArkaPlanKarar(SabitVerici('D', bekleme=1.0), 's', 'k', ['K', 'D'], None, 0.2)
        t0 = time.monotonic()
        arka.bekle()
        self.assertLess(time.monotonic() - t0, 0.6)
        self.assertEqual(arka.sonuc()[0], 'yedek')

    def test_izinsiz_yon_yedek(self):
        tur, _, _ = bekle(K.ArkaPlanKarar(SabitVerici('B'), 's', 'k', ['K', 'D'], None, 1.0))
        self.assertEqual(tur, 'yedek')


class TestSahteLLM(unittest.TestCase):
    def test_gidilmemis_komsuyu_secer(self):
        c = K.SahteLLM(gecikme=0).karar_ver('s', 'k', ['D', 'G'], DURUM)
        self.assertEqual(c.yon, 'D')
        self.assertTrue(c.gerekce)

    def test_cikis_varsa_cikar(self):
        d = {'secenekler': [dict(DURUM['secenekler'][0], yon='K'), dict(DURUM['secenekler'][1], yon='B', cikis=True)]}
        self.assertEqual(K.SahteLLM(gecikme=0).karar_ver('s', 'k', ['K', 'B'], d).yon, 'B')

    def test_esitlikte_geldigi_yone_donmez(self):
        ortak = {'komsu_ziyaret': 1, 'gecis': 1, 'koridor_m': 0.9, 'dis_duvar': 2, 'cikis': False}
        d = {'secenekler': [dict(ortak, yon='K', geldigi=True), dict(ortak, yon='D', geldigi=False)]}
        for seed in range(10):
            self.assertEqual(K.SahteLLM(gecikme=0, seed=seed).karar_ver('s', 'k', ['K', 'D'], d).yon, 'D')

    def test_gerekcede_turkce_kucuk_harf(self):
        d = {'secenekler': [{'yon': 'B', 'komsu_ziyaret': 2, 'gecis': 1, 'koridor_m': 0.9, 'dis_duvar': 1,
                             'cikis': False, 'geldigi': False}]}
        self.assertEqual(K.SahteLLM(gecikme=0).karar_ver('s', 'k', ['B'], d).gerekce, 'En az gezilen yön batı.')

    def test_hep_izinli_doner(self):
        for seed in range(20):
            c = K.SahteLLM(gecikme=0, seed=seed).karar_ver('s', 'k', ['K', 'B'], {'secenekler': []})
            self.assertIn(c.yon, ['K', 'B'])


if __name__ == '__main__':
    unittest.main()
