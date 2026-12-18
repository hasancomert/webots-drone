import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import ayarlar as A  # noqa: E402


class AyarlarTest(unittest.TestCase):
    def test_varsayilanlar(self):
        a = A.ayarlar([], {})
        self.assertEqual((a.n, a.boy, a.irtifa), (5, 0.6, 0.3))
        self.assertEqual(a.mod, 'llm')
        self.assertEqual(a.ollama, 'http://127.0.0.1:11434')
        self.assertEqual(a.sure, 10.0)
        self.assertFalse(a.gerekce)
        self.assertIsNone(a.cekirdek)  # Ollama kendi seçer
        self.assertIsNone(a.sonuc)
        self.assertIsNone(a.ekran)
        self.assertFalse(a.cik)
        self.assertEqual(a.zaman_siniri, 240.0)
        self.assertFalse(a.duraklat)

    def test_dort_mod(self):
        for mod in ('llm', 'llm-kisitli', 'sahte', 'klasik'):
            self.assertEqual(A.ayarlar([f'--mod={mod}'], {}).mod, mod)

    def test_duraklat(self):
        self.assertTrue(A.ayarlar([], {'LABIRENT_DURAKLAT': '1'}).duraklat)

    def test_gerekce(self):
        self.assertTrue(A.ayarlar([], {'LABIRENT_GEREKCE': '1'}).gerekce)

    def test_controller_argumanlari(self):
        a = A.ayarlar(['--n=4', '--boy=0.5', '--irtifa=0.25', '--mod=sahte', '--model=gemma3:4b'], {})
        self.assertEqual((a.n, a.boy, a.irtifa, a.mod, a.model), (4, 0.5, 0.25, 'sahte', 'gemma3:4b'))

    def test_ortam_degiskeni_argumani_ezer(self):
        a = A.ayarlar(['--mod=llm', '--model=x'], {'LABIRENT_MOD': 'klasik', 'LABIRENT_MODEL': 'y'})
        self.assertEqual((a.mod, a.model), ('klasik', 'y'))

    def test_ortamdan_sure_sonuc_cik_ollama_ekran_zaman(self):
        a = A.ayarlar([], {'LABIRENT_SURE': '2.5', 'LABIRENT_SONUC': '/tmp/s.json', 'LABIRENT_CIK': '1',
                           'LABIRENT_OLLAMA': 'http://10.0.0.5:11434', 'LABIRENT_EKRAN': '/tmp/g',
                           'LABIRENT_ZAMAN': '120'})
        self.assertEqual(a.sure, 2.5)
        self.assertEqual(a.sonuc, Path('/tmp/s.json'))
        self.assertTrue(a.cik)
        self.assertEqual(a.ollama, 'http://10.0.0.5:11434')
        self.assertEqual(a.ekran, Path('/tmp/g'))
        self.assertEqual(a.zaman_siniri, 120.0)

    def test_bos_ortam_degiskeni_yok_sayilir(self):
        a = A.ayarlar(['--mod=sahte'], {'LABIRENT_MOD': '', 'LABIRENT_CIK': '0'})
        self.assertEqual(a.mod, 'sahte')
        self.assertFalse(a.cik)

    def test_gecersiz_mod(self):
        with self.assertRaises(ValueError):
            A.ayarlar([], {'LABIRENT_MOD': 'uydurma'})
        with self.assertRaises(ValueError):
            A.ayarlar(['--mod=uydurma'], {})

    def test_gecersiz_sure(self):
        for deger in ('abc', '0', '-1'):
            with self.assertRaises(ValueError):
                A.ayarlar([], {'LABIRENT_SURE': deger})

    def test_cekirdek(self):
        self.assertEqual(A.ayarlar([], {'LABIRENT_CEKIRDEK': '3'}).cekirdek, 3)
        for deger in ('abc', '0', '2.5'):
            with self.assertRaises(ValueError):
                A.ayarlar([], {'LABIRENT_CEKIRDEK': deger})

    def test_bilinmeyen_arguman_yok_sayilir(self):
        self.assertEqual(A.ayarlar(['--bilinmeyen=1', '--n=6'], {}).n, 6)


if __name__ == '__main__':
    unittest.main()
