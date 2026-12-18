import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

from guvenlik import kesif_yonu  # noqa: E402


def a(*yonler):
    return {y: y in yonler for y in 'KDGB'}


class KesifYonuTest(unittest.TestCase):
    """Güvenlik katmanı: bilinen haritada en yakın keşfedilmemiş kapıya en kısa yol."""

    def test_bulunulan_hucrede_cikis_varsa_cikar(self):
        # (0,2) batı kenarında; batısı labirentin dışı, doğusu hiç gidilmemiş hücre
        self.assertEqual(kesif_yonu({(0, 2): a('B', 'D')}, (0, 2), 5), 'B')

    def test_gidilmemis_komsuya_gider(self):
        harita = {(2, 2): a('K', 'D'), (2, 3): a('G')}
        self.assertEqual(kesif_yonu(harita, (2, 2), 5), 'D')

    def test_cikmazdan_en_yakin_kapiya_geri_doner(self):
        harita = {(2, 2): a('K', 'D'), (2, 3): a('G')}
        self.assertEqual(kesif_yonu(harita, (2, 3), 5), 'G')

    def test_bilinen_cikis_yakindaki_kapiya_tercih_edilir(self):
        # Kuzeydeki (2,3) hiç gidilmedi ama çıkış iki hücre doğuda biliniyor: oraya gidilir.
        harita = {(2, 2): a('K', 'D'), (3, 2): a('B', 'D'), (4, 2): a('B', 'D')}
        self.assertEqual(kesif_yonu(harita, (2, 2), 5), 'D')

    def test_kapi_kalmadiysa_hata(self):
        with self.assertRaises(RuntimeError):
            kesif_yonu({(2, 2): a('K'), (2, 3): a('G')}, (2, 2), 5)


if __name__ == '__main__':
    unittest.main()
