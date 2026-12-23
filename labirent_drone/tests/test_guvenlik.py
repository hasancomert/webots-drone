import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402
from guvenlik import gereksiz_mi, kesif_yonu, yararli_yonler, yon_bilgisi, yon_rotasi  # noqa: E402
from karar import etiket  # noqa: E402
from pilot import Pilot  # noqa: E402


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



class YonBilgisiTest(unittest.TestCase):
    """İsteme giden harita bilgisi: o yönden, bulunulan hücreye geri dönmeden, keşfedilmemiş bir
    hücreye ve bilinen çıkışa en az kaç hamle var."""

    HARITA = {(2, 2): a('K', 'D', 'B'), (2, 3): a('G'), (1, 2): a('D', 'B')}

    def test_gidilmemis_komsu_bir_hamle(self):
        self.assertEqual(yon_bilgisi(self.HARITA, (2, 2), 'D', 5), {'kesif': 1, 'cikis': None})

    def test_gezilmis_koldan_kesfedilmemis_yere_uzaklik(self):
        # batıdaki (1,2) gezildi; onun batısındaki (0,2) hiç gidilmedi: 2 hamle
        self.assertEqual(yon_bilgisi(self.HARITA, (2, 2), 'B', 5), {'kesif': 2, 'cikis': None})

    def test_tamamen_gezilmis_kol_geri_donmeden_sayilmaz(self):
        # kuzeydeki (2,3) çıkmaz; doğudaki kapıya ancak (2,2)'ye geri dönerek gidilir
        self.assertEqual(yon_bilgisi(self.HARITA, (2, 2), 'K', 5), {'kesif': None, 'cikis': None})

    def test_bilinen_cikisa_uzaklik(self):
        harita = {(2, 2): a('K', 'D'), (3, 2): a('B', 'D'), (4, 2): a('B', 'D')}
        self.assertEqual(yon_bilgisi(harita, (2, 2), 'D', 5), {'kesif': None, 'cikis': 3})
        self.assertEqual(yon_bilgisi(harita, (4, 2), 'D', 5), {'kesif': None, 'cikis': 1})


class YonRotasiTest(unittest.TestCase):
    """Model bilinen bir yönü seçince sormadan gidilecek yol: o yoldaki en yakın keşif noktasına."""

    KORIDOR = {(2, 1): a('K', 'D'), (2, 2): a('K', 'G'), (2, 3): a('K', 'G'), (2, 4): a('G')}

    def test_gidilmemis_komsu_ve_disari_tek_hamle(self):
        self.assertEqual(yon_rotasi({(2, 2): a('K', 'D')}, (2, 2), 'K', 5), ['K'])
        self.assertEqual(yon_rotasi({(0, 2): a('B', 'D')}, (0, 2), 'B', 5), ['B'])

    def test_bilinen_koridordan_kesif_noktasina(self):
        # (2,3)'ten güneye: (2,2) gezildi, (2,1)'in doğusu gidilmedi; keşif noktası (2,1)
        self.assertEqual(yon_rotasi(self.KORIDOR, (2, 3), 'G', 5), ['G', 'G'])

    def test_gezilmis_kol_tek_hamle(self):
        # kuzeydeki (2,4) çıkmaz: o yolda gidilecek yer yok
        self.assertEqual(yon_rotasi(self.KORIDOR, (2, 3), 'K', 5), ['K'])

    def test_bulunulan_hucreden_gecmez(self):
        # (2,2)'den kuzeye: tek keşif noktası (2,1), ama oraya ancak (2,2)'den geçilerek gidilir
        self.assertEqual(yon_rotasi(self.KORIDOR, (2, 2), 'K', 5), ['K'])

    def test_uzunluk_istemdeki_kesif_bilgisiyle_tutarli(self):
        # istemde "o yoldan k hamlede keşfedilmemiş bir yere varılır" yazan yönün yolu k-1 hamle sürer
        for seed in range(1, 31):
            lab = L.Labirent(5, seed)
            p = Pilot(5, lab.baslangic, 'llm', yol_takibi=False)
            for _ in range(200):
                adim = p.adim({y: lab.acik_mi(p.hafiza.hucre, y) for y in L.YONLER})
                h = p.hafiza
                for y in adim.yonler if adim.sor else []:
                    b = yon_bilgisi(h.acik, h.hucre, y, 5)
                    if b['kesif'] and b['cikis'] is None and L.komsu(h.hucre, y) in h.acik:
                        self.assertEqual(len(yon_rotasi(h.acik, h.hucre, y, 5)), b['kesif'] - 1)
                p.ilerle(adim.yonler[-1])
                if h.bitti:
                    break



class GereksizTest(unittest.TestCase):
    """Tamamen gezilmiş kol (istemdeki GEREKSİZ): o yoldan, bu hücreye dönmeden, ne keşfedilmemiş
    bir yere ne de bilinen bir çıkışa varılır. Çıkış o tarafta olamaz; modele sunulmaz."""

    KORIDOR = YonRotasiTest.KORIDOR

    def test_tamamen_gezilmis_kol(self):
        self.assertTrue(gereksiz_mi(self.KORIDOR, (2, 3), 'K', 5))     # (2,4) çıkmaz
        self.assertFalse(gereksiz_mi(self.KORIDOR, (2, 3), 'G', 5))    # (2,1)'in doğusu gidilmedi

    def test_gidilmemis_komsu_ve_disari_gereksiz_degil(self):
        self.assertFalse(gereksiz_mi({(2, 2): a('K', 'D')}, (2, 2), 'K', 5))
        self.assertFalse(gereksiz_mi({(0, 2): a('B', 'D')}, (0, 2), 'B', 5))

    def test_bilinen_cikisa_giden_kol_gereksiz_degil(self):
        harita = {(2, 2): a('K', 'D'), (3, 2): a('B', 'D'), (4, 2): a('B', 'D')}
        self.assertFalse(gereksiz_mi(harita, (2, 2), 'D', 5))

    def test_yararli_yonler_gereksizi_cikarir(self):
        self.assertEqual(yararli_yonler(self.KORIDOR, (2, 3), ['K', 'G'], 5), ['G'])
        self.assertEqual(yararli_yonler(self.KORIDOR, (2, 1), ['K', 'D'], 5), ['D'])   # kuzey çıkmaz koridor
        self.assertEqual(yararli_yonler({(2, 2): a('K', 'G')}, (2, 2), ['K', 'G'], 5), ['K', 'G'])

    def test_hepsi_gereksizse_hepsi_kalir(self):
        # tutarsız harita: hiçbir yönde keşfedilecek yer yok; seçenekler olduğu gibi kalır
        harita = {(2, 2): a('D'), (3, 2): a('B')}
        self.assertEqual(yararli_yonler(harita, (2, 2), ['D'], 5), ['D'])

    def test_istemdeki_etiketle_ayni(self):
        # gereksiz_mi, karar.etiket'in GEREKSİZ dediği seçeneklerde doğru, ötekilerde yanlış
        for seed in range(1, 21):
            lab = L.Labirent(5, seed)
            p = Pilot(5, lab.baslangic, 'llm', yol_takibi=False, gereksizi_ele=False)
            for _ in range(200):
                adim = p.adim({y: lab.acik_mi(p.hafiza.hucre, y) for y in L.YONLER})
                if adim.sor:
                    h = p.hafiza
                    for s in p.durum({y: 0.9 for y in L.YONLER})['secenekler']:
                        self.assertEqual(gereksiz_mi(h.acik, h.hucre, s['yon'], 5), etiket(s) == 'GEREKSİZ')
                p.ilerle(adim.yonler[-1])
                if p.hafiza.bitti:
                    break


if __name__ == '__main__':
    unittest.main()
