"""tools/istem_deneyi.py: deneyde modele giden istem, controller'ınkiyle aynı mı (Ollama gerekmez)."""
import sys
import unittest
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(PROJE / 'tools'))

import istem_deneyi as I  # noqa: E402
import karar  # noqa: E402

KAYIT = PROJE / 'sonuclar' / '2b_qwen2.5-3b_etiketli_kararlar.jsonl'
SEEDLER = list(range(1, 11))


class IstemAyniTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.durumlar = I.durumlar(KAYIT, SEEDLER, 5, 2, 'GEREKSİZ')

    def test_bilinen_cikisli_durum_var(self):
        # aşağıdaki karşılaştırma bilinen çıkışa giden GEZİLDİ satırlarını da kapsasın
        self.assertTrue(any(s.get('bilinen_cikis') is not None for d in self.durumlar for s in d['secenekler']))

    def test_sistem_mesaji_karar_ile_ayni(self):
        self.assertEqual(I.sistem(5, 'GEREKSİZ', 'hedef'), karar.sistem_mesaji(5))
        self.assertEqual(I.sistem(5, 'GEREKSİZ', 'hedef-s'), karar.sistem_mesaji(5))

    def test_kullanici_mesaji_karar_ile_ayni(self):
        for d in self.durumlar:
            self.assertEqual(I.kullanici(d, 'GEREKSİZ'), karar.kullanici_mesaji(d))

    def test_baska_etiket_adi_yalniz_adi_degistirir(self):
        self.assertEqual(I.sistem(5, 'ÇIKMAZ', 'hedef'), karar.sistem_mesaji(5).replace('GEREKSİZ', 'ÇIKMAZ'))


class GeriDonusTest(unittest.TestCase):
    def test_yalniz_geri_donulecek_durumlar(self):
        ds = I.durumlar(KAYIT, SEEDLER, 5, 2, 'GEREKSİZ', geri_donus=True)
        self.assertGreater(len(ds), 20)
        for d in ds:
            turler = {I.tur(s, 'GEREKSİZ') for s in d['secenekler']}
            self.assertIn('GEZİLDİ', turler)
            self.assertFalse(turler & {'YENİ', 'ÇIKIŞ'})
            # bilinen çıkış yok: yeni pilot çıkışı görünce sormadan çıkar, böyle durum artık oluşmaz
            self.assertTrue(all(s.get('bilinen_cikis') is None for s in d['secenekler']))


class PuanTest(unittest.TestCase):
    def secenek(self, **k):
        s = {'cikis': False, 'komsu_ziyaret': 1, 'kesif': None, 'bilinen_cikis': None}
        s.update(k)
        return s

    def test_bilinen_cikis_yeni_ve_gezildiden_iyi(self):
        cikisa = self.secenek(bilinen_cikis=7)
        self.assertLess(I.puan(cikisa, 'GEREKSİZ'), I.puan(self.secenek(komsu_ziyaret=0), 'GEREKSİZ'))
        self.assertLess(I.puan(cikisa, 'GEREKSİZ'), I.puan(self.secenek(kesif=1), 'GEREKSİZ'))
        self.assertLess(I.puan(self.secenek(bilinen_cikis=3), 'GEREKSİZ'), I.puan(cikisa, 'GEREKSİZ'))

    def test_en_yakin_gezildi_en_iyi(self):
        self.assertLess(I.puan(self.secenek(kesif=2), 'GEREKSİZ'), I.puan(self.secenek(kesif=5), 'GEREKSİZ'))
        self.assertLess(I.puan(self.secenek(kesif=5), 'GEREKSİZ'), I.puan(self.secenek(), 'GEREKSİZ'))


if __name__ == '__main__':
    unittest.main()
