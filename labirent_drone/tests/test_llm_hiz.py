import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(KOK / 'tools'))

import llm_hiz_testi as H  # noqa: E402
from karar import LLMCevabi, LLMHatasi, kullanici_mesaji  # noqa: E402


class SahteSaat:
    def __init__(self, adimlar):
        self.adimlar = list(adimlar)
        self.t = 0.0

    def __call__(self):
        self.t += self.adimlar.pop(0) if self.adimlar else 0.0
        return self.t


class SiraliVerici:
    """Sırayla geçerli cevap ya da hata döndürür."""

    def __init__(self, gecerli_mi):
        self.gecerli_mi = list(gecerli_mi)

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        if self.gecerli_mi.pop(0):
            return LLMCevabi(izinli[0], 'deneme', 0.0, '{}')
        raise LLMHatasi('bozuk cevap')


class KaydedenVerici:
    """İlk seçeneği seçer, aldığı sistem istemini saklar."""

    def __init__(self, gerekce):
        self.gerekce, self.sistemler = gerekce, []

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        self.sistemler.append(sistem)
        return LLMCevabi(izinli[0], '', 0.0, '{}')


class OrnekDurumlarTest(unittest.TestCase):
    def test_gercek_labirentten_kavsak_durumlari(self):
        durumlar = H.ornek_durumlar(seed=121, adet=3)
        self.assertEqual(len(durumlar), 3)
        for d in durumlar:
            self.assertGreaterEqual(len(d['secenekler']), 2)
            for s in d['secenekler']:
                self.assertGreater(s['koridor_m'], 0.5)
                self.assertLessEqual(s['koridor_m'], 2.0)
            self.assertIn('Hangi yönü seçiyorsun?', kullanici_mesaji(d))

    def test_llm_modundaki_gibi_butun_acik_yonler(self):
        durumlar = H.ornek_durumlar(seed=121, adet=5)
        # llm modunda koridorda da sorulur, bu yüzden geldiği yön de seçeneklerde olur
        self.assertTrue(any(s['geldigi'] for d in durumlar for s in d['secenekler']))


class OlcTest(unittest.TestCase):
    def test_sure_ve_gecerlilik(self):
        durumlar = H.ornek_durumlar(seed=121, adet=2)
        # her çağrı iki saat okuması: başta ve sonda (0 -> 1,2 sn; 0 -> 4,0 sn)
        saat = SahteSaat([0.0, 1.2, 0.0, 4.0])
        sonuc = H.olc(SiraliVerici([True, False]), durumlar, saat=saat)
        self.assertEqual(sonuc['sureler'], [1.2, 4.0])
        self.assertEqual(sonuc['gecerli'], 1)
        self.assertEqual(sonuc['toplam'], 2)
        self.assertEqual(len(sonuc['hatalar']), 1)
        # Türkçe gerekçenin kalitesi model seçiminde önemli: örnek cevaplar saklanır
        self.assertEqual(sonuc['ornekler'], [(durumlar[0]['secenekler'][0]['yon'], 'deneme')])


    def test_istem_modelin_gerekce_bayragina_uyar(self):
        durumlar = H.ornek_durumlar(seed=121, adet=1)
        for gerekce in (False, True):
            v = KaydedenVerici(gerekce)
            H.olc(v, durumlar)
            self.assertEqual('"gerekce"' in v.sistemler[0], gerekce)


class OnerTest(unittest.TestCase):
    def test_hepsi_gecerli_ve_sinira_sigan_en_hizli_secilir(self):
        sonuclar = {
            'hizli-ama-bozuk': {'sureler': [0.5, 0.6], 'gecerli': 1, 'toplam': 2, 'hatalar': ['x']},
            'yavas': {'sureler': [2.5, 3.5], 'gecerli': 2, 'toplam': 2, 'hatalar': []},
            'iyi': {'sureler': [1.0, 1.4], 'gecerli': 2, 'toplam': 2, 'hatalar': []},
            'daha-yavas-iyi': {'sureler': [1.5, 1.6], 'gecerli': 2, 'toplam': 2, 'hatalar': []},
        }
        self.assertEqual(H.oner(sonuclar, sinir=3.0), 'iyi')

    def test_uygun_yoksa_none(self):
        self.assertIsNone(H.oner({'yavas': {'sureler': [3.5], 'gecerli': 1, 'toplam': 1, 'hatalar': []}}, sinir=3.0))
        self.assertIsNone(H.oner({'yok': None}, sinir=3.0))

    def test_varsayilan_sinir_controller_ile_ayni(self):
        # controller'ın varsayılan süre sınırı (LABIRENT_SURE) 10 sn; 5 sn'lik model uygun sayılmalı
        self.assertEqual(H.oner({'model': {'sureler': [5.0], 'gecerli': 1, 'toplam': 1, 'hatalar': []}}), 'model')


class KomutSatiriTest(unittest.TestCase):
    def test_hicbir_modele_ulasilamazsa_suresini_degil_baglantiyi_soyler(self):
        import contextlib
        import io
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            kod = H.main(['m1', 'm2', '--url', 'http://127.0.0.1:9', '--tekrar', '1'])
        son = cikti.getvalue().strip().splitlines()[-1]
        self.assertEqual(kod, 1)
        self.assertIn("Ollama'ya ulaşılamadı", son)
        self.assertNotIn('sınırına', son)


if __name__ == '__main__':
    unittest.main()
