import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(KOK / 'tools'))

import degerlendir_2b as D  # noqa: E402
import karar as K  # noqa: E402
from labirent import Labirent  # noqa: E402


class HataVeren:
    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        raise K.LLMHatasi('bağlantı yok')


class GeriDonen:
    """Kötü model: geldiği yöne döner (iki hücre arasında gidip gelir)."""

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        geri = [s['yon'] for s in durum['secenekler'] if s['geldigi']]
        yon = geri[0] if geri else izinli[0]
        return K.LLMCevabi(yon, 'geri dönüyorum', 0.0, json.dumps({'yon': K.YON_JSON[yon]}))


class Kaydeden:
    """İlk seçeneği seçer, aldığı sistem istemini saklar."""

    def __init__(self, gerekce):
        self.gerekce, self.sistemler = gerekce, []

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        self.sistemler.append(sistem)
        return K.LLMCevabi(izinli[0], '', 0.0, json.dumps({'yon': K.YON_JSON[izinli[0]]}))


class CalistirTest(unittest.TestCase):
    def test_istem_modelin_gerekce_bayragina_uyar(self):
        for gerekce in (False, True):
            v = Kaydeden(gerekce)
            D.calistir(Labirent(5, 1), 'llm', v, hamle_siniri=20)   # ilk 8 hamle koridor: sorulmaz
            self.assertTrue(v.sistemler)
            self.assertEqual('"gerekce"' in v.sistemler[0], gerekce)

    def test_klasik_ve_sahte_her_labirentten_cikar(self):
        for seed in range(1, 21):
            lab = Labirent(5, seed)
            for mod, verici in (('klasik', None), ('sahte', K.SahteLLM(gecikme=0, seed=seed))):
                satir, _ = D.calistir(lab, mod, verici)
                self.assertTrue(satir['basari'], (seed, mod))
                toplam = sum(satir[k] for k in ('llm', 'yedek', 'guvenlik', 'tremaux', 'otomatik'))
                self.assertEqual(toplam, satir['hamle'])
                self.assertGreaterEqual(satir['hamle'], satir['en_kisa'])

    def test_cevap_vermeyen_modelle_guvenlik_katmani_cikarir(self):
        satir, kararlar = D.calistir(Labirent(5, 7), 'llm', HataVeren())
        self.assertTrue(satir['basari'])
        self.assertEqual(satir['llm'], 0)
        self.assertGreater(satir['yedek'], 0)
        yedekler = [k for k in kararlar if k['kaynak'] == 'yedek']
        self.assertIn('bağlantı yok', yedekler[0]['gerekce'])

    def test_donguye_giren_modelle_butce_guvenlik_katmanina_gecer(self):
        satir, _ = D.calistir(Labirent(5, 3), 'llm', GeriDonen(), butce=30)
        self.assertTrue(satir['basari'])
        self.assertGreater(satir['guvenlik'], 0)
        self.assertGreaterEqual(satir['hamle'], 30)

    def test_llm_kararinin_ham_kaydi(self):
        satir, kararlar = D.calistir(Labirent(5, 121), 'sahte', K.SahteLLM(gecikme=0))
        sorulan = [k for k in kararlar if k['kaynak'] == 'llm']
        self.assertEqual(len(sorulan), satir['llm'])
        self.assertIn('Hangi yönü seçiyorsun?', sorulan[0]['istem'])
        self.assertIn('"yon"', sorulan[0]['ham'])
        self.assertIn(sorulan[0]['yon'], sorulan[0]['secenekler'])


class KomutSatiriTest(unittest.TestCase):
    def test_csv_ve_jsonl_yazar(self):
        with tempfile.TemporaryDirectory() as d:
            cikti, ham = Path(d) / 'a.csv', Path(d) / 'k.jsonl'
            with redirect_stdout(io.StringIO()) as yazi:
                kod = D.main(['--seedler', '1-3', '--modlar', 'klasik,sahte', '--cikti', str(cikti),
                              '--ham', str(ham)])
            self.assertEqual(kod, 0)
            with cikti.open(encoding='utf-8', newline='') as f:
                satirlar = list(csv.DictReader(f))
            self.assertEqual(len(satirlar), 6)
            self.assertEqual({s['mod'] for s in satirlar}, {'klasik', 'sahte'})
            kayitlar = [json.loads(x) for x in ham.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(kayitlar)
            self.assertEqual({k['mod'] for k in kayitlar}, {'klasik', 'sahte'})
            self.assertIn('sahte: 3/3 çıktı', yazi.getvalue())

    def test_gerekce_bayragi_kabul_edilir(self):
        with tempfile.TemporaryDirectory() as d:
            with redirect_stdout(io.StringIO()):
                kod = D.main(['--seedler', '1', '--modlar', 'sahte', '--gerekce',
                              '--cikti', str(Path(d) / 'a.csv')])
            self.assertEqual(kod, 0)


if __name__ == '__main__':
    unittest.main()
