import random
import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402
from tremaux import Tremaux  # noqa: E402

KAPALI = {'K': False, 'D': False, 'G': False, 'B': False}


def acik(*yonler):
    d = dict(KAPALI)
    d.update({y: True for y in yonler})
    return d


def coz(lab, secici, sinir=10000):
    """Labirenti gerçek duvarlarla çözer; (gezgin, seçim sayısı) döndürür."""
    nav = Tremaux(lab.n, lab.baslangic)
    secim = 0
    for _ in range(sinir):
        nav.gozlem({y: lab.acik_mi(nav.hucre, y) for y in L.YONLER})
        s = nav.secenekler()
        if s.tur == 'secim':
            secim += 1
            assert len(s.izinli) >= 2
        else:
            assert len(s.izinli) == 1
        nav.ilerle(secici(s.izinli))
        if nav.bitti:
            return nav, secim
    raise AssertionError('çıkış bulunamadı')


class TestTremauxKurallari(unittest.TestCase):
    def test_baslangicta_birden_fazla_acik_yol_secimdir(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K', 'D'))
        s = nav.secenekler()
        self.assertEqual((s.tur, s.izinli), ('secim', ['K', 'D']))

    def test_koridor_zorunlu(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K'))
        self.assertEqual(nav.secenekler().tur, 'zorunlu')
        nav.ilerle('K')
        nav.gozlem(acik('K', 'G'))
        s = nav.secenekler()
        self.assertEqual((s.tur, s.izinli), ('zorunlu', ['K']))

    def test_cikmazda_geri_doner(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K'))
        nav.secenekler()
        nav.ilerle('K')
        nav.gozlem(acik('G'))
        s = nav.secenekler()
        self.assertEqual((s.tur, s.izinli), ('zorunlu', ['G']))
        self.assertIn('Çıkmaz', s.kural)

    def test_dongu_kapaninca_geldigi_yoldan_doner(self):
        nav = Tremaux(5, (1, 1))
        adimlar = [(acik('K', 'D'), 'K'), (acik('G', 'D'), 'D'), (acik('B', 'G'), 'G'), (acik('K', 'B'), 'B')]
        for gorulen, yon in adimlar:
            nav.gozlem(gorulen)
            self.assertIn(yon, nav.secenekler().izinli)
            nav.ilerle(yon)
        self.assertEqual(nav.hucre, (1, 1))
        nav.gozlem(acik('K', 'D'))
        s = nav.secenekler()
        self.assertEqual((s.tur, s.izinli), ('zorunlu', ['D']))
        self.assertIn('geri', s.kural)

    def test_dis_duvarda_aciklik_varsa_cikar(self):
        nav = Tremaux(5, (2, 4))
        nav.gozlem(acik('K', 'G', 'D'))
        s = nav.secenekler()
        self.assertEqual((s.tur, s.izinli), ('cikis', ['K']))
        nav.ilerle('K')
        self.assertTrue(nav.bitti)

    def test_izinsiz_yone_ilerlemek_hata(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K'))
        nav.secenekler()
        with self.assertRaises(ValueError):
            nav.ilerle('D')

    def test_gecis_sayisi_gidip_donunce_iki(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K'))
        nav.secenekler()
        nav.ilerle('K')
        self.assertEqual(nav.gecis_sayisi((2, 2), 'K'), 1)
        nav.gozlem(acik('G'))
        nav.secenekler()
        nav.ilerle('G')
        self.assertEqual(nav.gecis_sayisi((2, 2), 'K'), 2)
        self.assertEqual(nav.gecis_sayisi((2, 3), 'G'), 2)
        self.assertEqual(nav.ziyaret[(2, 2)], 2)


class TestSerbestHareket(unittest.TestCase):
    """LLM tam yetkiliyken yönü Trémaux değil model seçer; Trémaux yalnız hafıza tutar."""

    def test_tremauxnun_izin_vermedigi_acik_yone_gidilir(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K', 'D'))
        nav.ilerle('K', serbest=True)
        nav.gozlem(acik('G', 'D'))
        self.assertEqual(nav.secenekler().izinli, ['D'])  # Trémaux yalnız doğuya izin verir
        nav.ilerle('G', serbest=True)                      # model geri dönmeyi seçti
        self.assertEqual(nav.hucre, (2, 2))
        self.assertEqual(nav.hamleler, ['K', 'G'])
        self.assertEqual(nav.gecis_sayisi((2, 2), 'K'), 2)
        self.assertEqual(nav.gelinen, 'K')

    def test_serbest_hareket_de_duvara_gidemez(self):
        nav = Tremaux(5, (2, 2))
        nav.gozlem(acik('K'))
        with self.assertRaises(ValueError):
            nav.ilerle('D', serbest=True)


class TestTremauxGaranti(unittest.TestCase):
    def test_her_seciciyle_her_labirentten_cikar(self):
        rng = random.Random(1)
        seciciler = {
            'ilk': lambda izinli: izinli[0],
            'son': lambda izinli: izinli[-1],
            'rastgele': lambda izinli: rng.choice(izinli),
        }
        toplam_secim = 0
        for seed in range(200):
            n = 4 + seed % 4
            dongu = seed % 5
            lab = L.Labirent(n, seed, dongu=dongu)
            gecit = n * n - 1 + dongu + 1  # iç geçitler + çıkış
            for ad, secici in seciciler.items():
                with self.subTest(seed=seed, secici=ad):
                    nav, secim = coz(lab, secici)
                    toplam_secim += secim
                    self.assertLessEqual(len(nav.hamleler), 2 * gecit)
                    self.assertEqual(nav.hucre, L.komsu(*lab.cikis))
        self.assertGreater(toplam_secim, 200)


if __name__ == '__main__':
    unittest.main()
