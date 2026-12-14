import re
import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import ekran as E  # noqa: E402


class SayiTest(unittest.TestCase):
    def test_ondalik_virgul(self):
        self.assertEqual(E.sayi(1.26), '1,3')
        self.assertEqual(E.sayi(12), '12,0')


class SatirBolTest(unittest.TestCase):
    def test_kisa_metin_tek_satir(self):
        self.assertEqual(E.satir_bol('Kuzey hiç gezilmedi.', 40), ['Kuzey hiç gezilmedi.'])

    def test_kelime_sinirindan_boler(self):
        self.assertEqual(E.satir_bol('Kuzey tarafı hiç gezilmedi', 20), ['Kuzey tarafı hiç', 'gezilmedi'])

    def test_tasan_ikinci_satir_kelime_atip_uc_nokta_alir(self):
        self.assertEqual(E.satir_bol('Kuzey tarafı hiç gezilmedi ve koridor uzun görünüyor', 25),
                         ['Kuzey tarafı hiç', 'gezilmedi ve koridor…'])

    def test_en_fazla_iki_satir_ve_uc_nokta(self):
        satirlar = E.satir_bol('bir iki üç dört beş altı yedi sekiz dokuz on', 10)
        self.assertEqual(len(satirlar), 2)
        self.assertTrue(satirlar[-1].endswith('…'))
        self.assertTrue(all(len(s) <= 10 for s in satirlar))


class IzDugumuTest(unittest.TestCase):
    def ceviri(self, metin):
        return tuple(map(float, re.search(r'translation (\S+) (\S+) (\S+)', metin).groups()))

    def test_ayni_gecit_iki_yonden_ayni_ad(self):
        a = E.iz_dugumu((2, 2), (2, 3), 1, 5, 0.6)
        b = E.iz_dugumu((2, 3), (2, 2), 1, 5, 0.6)
        self.assertEqual(E.iz_adi((2, 2), (2, 3)), E.iz_adi((2, 3), (2, 2)))
        self.assertEqual(a, b)
        self.assertTrue(a.startswith(f'DEF {E.iz_adi((2, 2), (2, 3))} Pose'))

    def test_konum_ve_eksen(self):
        metin = E.iz_dugumu((2, 2), (3, 2), 1, 5, 0.6)  # doğuya: x ekseni boyunca
        x, y, _ = self.ceviri(metin)
        self.assertAlmostEqual(x, 0.3)
        self.assertAlmostEqual(y, 0.0)
        sx, sy, _ = map(float, re.search(r'size (\S+) (\S+) (\S+)', metin).groups())
        self.assertGreater(sx, sy)

    def test_disari_giden_iz(self):
        metin = E.iz_dugumu((4, 0), (4, -1), 1, 5, 0.6)
        x, y, _ = self.ceviri(metin)
        self.assertAlmostEqual(x, 1.2)
        self.assertAlmostEqual(y, -1.5)

    def test_iki_kez_kirmizi_ve_ustte(self):
        bir = E.iz_dugumu((2, 2), (2, 3), 1, 5, 0.6)
        iki = E.iz_dugumu((2, 2), (2, 3), 2, 5, 0.6)
        self.assertIn(E.renk_metni(E.MAVI), bir)
        self.assertIn(E.renk_metni(E.KIRMIZI), iki)
        self.assertGreater(self.ceviri(iki)[2], self.ceviri(bir)[2])


if __name__ == '__main__':
    unittest.main()
