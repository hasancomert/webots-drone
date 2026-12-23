import re
import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import ekran as E  # noqa: E402
from pilot import Pilot  # noqa: E402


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


class SayacSatirlariTest(unittest.TestCase):
    SAYAC = {'llm': 45, 'yedek': 0, 'guvenlik': 0, 'tremaux': 0, 'otomatik': 2}

    def test_klasik_tremaux_ve_otomatik(self):
        sayac = dict(self.SAYAC, llm=0, tremaux=5, otomatik=14)
        self.assertEqual(E.sayac_satirlari('klasik', sayac), ['Trémaux 5 · Otomatik 14'])

    def test_guvenlik_yoksa_tek_satir(self):
        self.assertEqual(E.sayac_satirlari('llm', self.SAYAC), ['LLM 45 · Yedek 0 · Otomatik 2'])

    def test_guvenlik_ayri_satirda(self):
        sayac = dict(self.SAYAC, guvenlik=8)
        self.assertEqual(E.sayac_satirlari('llm', sayac),
                         ['LLM 45 · Yedek 0 · Otomatik 2', 'Güvenlik katmanı 8'])

    def test_sahte_modda_llm_yazmaz(self):
        # sahte mod elle yazılmış bir kuraldır; ekranda LLM gibi sayılmamalı
        self.assertEqual(E.sayac_satirlari('sahte', self.SAYAC), ['Sahte 45 · Yedek 0 · Otomatik 2'])

    def test_satirlar_sag_sutuna_sigar(self):
        # 1056 piksel genişliğindeki ekran görüntüsünde sağ sütuna ~37 karakter sığıyor.
        # Güvenlik sayacı aynı satıra eklenince satır pencereden taşıyordu.
        sayac = dict.fromkeys(self.SAYAC, 99)
        for mod in ('llm', 'llm-kisitli', 'sahte', 'klasik'):
            for satir in E.sayac_satirlari(mod, sayac):
                self.assertLessEqual(len(satir), 34, satir)


class KararBasligiTest(unittest.TestCase):
    def test_llm_karari(self):
        self.assertEqual(E.karar_basligi('llm', 'llm', 'DOĞU', 3.24),
                         ('Karar: DOĞU · LLM (3,2 sn)', E.YAZI_MAVI))

    def test_sahte_modda_sahte_llm_yazar(self):
        self.assertEqual(E.karar_basligi('sahte', 'llm', 'DOĞU', 0.8),
                         ('Karar: DOĞU · Sahte LLM (0,8 sn)', E.YAZI_MAVI))

    def test_yedek_tam_yetkide_guvenlik_katmani_kisitlida_tremaux(self):
        self.assertEqual(E.karar_basligi('llm', 'yedek', 'BATI', 10.0),
                         ('Karar: BATI · YEDEK (güvenlik katmanı)', E.YAZI_TURUNCU))
        self.assertEqual(E.karar_basligi('llm-kisitli', 'yedek', 'BATI', 10.0),
                         ('Karar: BATI · YEDEK (Trémaux)', E.YAZI_TURUNCU))

    def test_guvenlik_ve_tremaux(self):
        self.assertEqual(E.karar_basligi('llm', 'guvenlik', 'GÜNEY', None),
                         ('Karar: GÜNEY · GÜVENLİK KATMANI', E.YAZI_TURUNCU))
        self.assertEqual(E.karar_basligi('klasik', 'tremaux', 'KUZEY', None),
                         ('Karar: KUZEY · Trémaux', E.YAZI_KOYU))


def a(*yonler):
    return {y: y in yonler for y in 'KDGB'}


class HareketEkiTest(unittest.TestCase):
    """Otomatik hamlede durum satırına eklenen neden; açıklamalar pilotun kendisinden alınır."""

    def _yuru(self, p, harita, hamleler):
        for yon in hamleler:
            p.adim(harita[p.hafiza.hucre])
            p.ilerle(yon)
        return p.adim(harita[p.hafiza.hucre])

    def test_tek_yon_kalinca(self):
        # (2,3) çıkmazından dönünce (2,2)'de kuzey tamamen gezilmiş, yalnız güney kalır
        harita = {(2, 1): a('K', 'D'), (2, 2): a('K', 'G'), (2, 3): a('G')}
        adim = self._yuru(Pilot(5, (2, 1), 'llm'), harita, 'KKG')
        self.assertEqual(adim.kaynak, 'otomatik')
        self.assertEqual(E.hareket_eki(adim.aciklama), ' · öbür yollar tamamen gezildi')

    def test_yol_takibinde(self):
        # (2,4) çıkmazından dönüp (2,3)'te güneyi (GEZİLDİ) seçince (2,1)'e kadar sormadan gidilir
        harita = {(2, 1): a('K', 'D'), (2, 2): a('K', 'G'), (2, 3): a('K', 'G', 'B'), (2, 4): a('G')}
        adim = self._yuru(Pilot(5, (2, 1), 'llm'), harita, 'KKKGG')
        self.assertEqual(adim.kaynak, 'otomatik')
        self.assertEqual(E.hareket_eki(adim.aciklama), ' · seçilen yere gidiyor')

    def test_diger_hamlelerde_ek_yok(self):
        adim = Pilot(5, (2, 2), 'llm').adim(a('B'))    # çıkmaz
        self.assertEqual(E.hareket_eki(adim.aciklama), '')
        adim = Pilot(5, (2, 2), 'llm').adim(a('K', 'D'))
        self.assertTrue(adim.sor)
        self.assertEqual(E.hareket_eki(adim.aciklama), '')


class BitisOzetiTest(unittest.TestCase):
    SAYAC = {'llm': 45, 'yedek': 0, 'guvenlik': 8, 'tremaux': 0, 'otomatik': 2}

    def test_klasikte_yalniz_sure_ve_hamle(self):
        self.assertEqual(E.bitis_ozeti('klasik', 37.6, 15, self.SAYAC), '37,6 sn · 15 hamle')

    def test_llm_guvenlik_sayaciyla(self):
        self.assertEqual(E.bitis_ozeti('llm', 125.92, 55, self.SAYAC),
                         '125,9 sn · 55 hamle · LLM 45 karar · Yedek 0 · Güvenlik 8')

    def test_sahte_modda_sahte_llm_yazar(self):
        sayac = dict(self.SAYAC, llm=13, guvenlik=0)
        self.assertEqual(E.bitis_ozeti('sahte', 37.6, 15, sayac), '37,6 sn · 15 hamle · Sahte LLM 13 karar · Yedek 0')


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
