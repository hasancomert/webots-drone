import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402
from karar import SahteLLM  # noqa: E402
from pilot import Pilot  # noqa: E402


def a(*yonler):
    return {y: y in yonler for y in 'KDGB'}


def surdur(pilot, lab, secici, sinir=3000):
    """Pilotu labirentin gerçek duvarlarıyla çıkışa kadar yürütür; kaynakları döndürür."""
    kaynaklar = []
    for _ in range(sinir):
        adim = pilot.adim({y: lab.acik_mi(pilot.hafiza.hucre, y) for y in L.YONLER})
        if adim.sor:
            kaynaklar.append('llm')
            pilot.ilerle(secici(pilot, adim))
        else:
            kaynaklar.append(adim.kaynak)
            pilot.ilerle(adim.yonler[0])
        if pilot.hafiza.bitti:
            return kaynaklar
    raise AssertionError('çıkış bulunamadı')


def ilk_secenek(pilot, adim):
    return adim.yonler[0]


def sahte_llm(pilot, adim):
    durum = pilot.durum({y: 0.9 for y in 'KDGB'})
    return SahteLLM(gecikme=0).karar_ver('', '', adim.yonler, durum).yon


def geldigi_yone_doner(pilot, adim):
    """Kötü niyetli model: geldiği yöne geri döner, böylece iki hücre arasında gidip gelir."""
    geri = pilot.hafiza.gelinen
    return geri if geri in adim.yonler else adim.yonler[-1]


class TamYetkiTest(unittest.TestCase):
    def test_butun_acik_yonler_sorulur(self):
        p = Pilot(5, (2, 2), 'llm')
        adim = p.adim(a('K', 'D', 'G'))
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['K', 'D', 'G'])

    def test_koridorda_da_sorulur_tremaux_elemez(self):
        p = Pilot(5, (2, 2), 'llm')
        p.adim(a('K', 'D'))
        p.ilerle('K')
        adim = p.adim(a('D', 'G'))          # Trémaux burada yalnız D'ye izin verirdi
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['D', 'G'])
        p.ilerle('G')                       # model geri dönmeyi seçebilir
        self.assertEqual(p.hafiza.hucre, (2, 2))

    def test_cikmazda_sormadan_doner(self):
        p = Pilot(5, (2, 2), 'llm')
        adim = p.adim(a('B'))
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'otomatik'))

    def test_yedek_guvenlik_katmanindan(self):
        p = Pilot(5, (2, 2), 'llm')
        p.adim(a('K', 'D'))
        yon, aciklama = p.yedek()
        self.assertIn(yon, ['K', 'D'])
        self.assertTrue(aciklama.startswith('Güvenlik'))

    def test_durum_sorulan_seceneklerle(self):
        p = Pilot(5, (2, 2), 'llm')
        p.adim(a('K', 'D', 'G'))
        d = p.durum({y: 0.9 for y in 'KDGB'})
        self.assertEqual([s['yon'] for s in d['secenekler']], ['K', 'D', 'G'])

    def test_butce_dolunca_guvenlik_katmani_cikarir(self):
        for seed in range(1, 21):
            lab = L.Labirent(5, seed)
            p = Pilot(5, lab.baslangic, 'llm', butce=50)
            kaynaklar = surdur(p, lab, geldigi_yone_doner)
            self.assertTrue(p.hafiza.bitti)
            self.assertNotIn('llm', kaynaklar[50:])       # bütçeden sonra modele sorulmaz
            if len(kaynaklar) > 50:
                self.assertEqual(kaynaklar[50], 'guvenlik')

    def test_gidip_gelme_dongusunu_guvenlik_katmani_keser(self):
        # gerçek 3B model demo labirentinde iki hücre arasında 49 kez gidip geldi
        p = Pilot(5, (2, 2), 'llm')
        for yon, acik in (('K', a('K', 'D')), ('G', a('G', 'B')), ('K', a('K', 'D')), ('G', a('G', 'B'))):
            self.assertTrue(p.adim(acik).sor)   # dört hamleyi de model seçer
            p.ilerle(yon)
        adim = p.adim(a('K', 'D'))              # (2,2): K, G, K, G'den sonra
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['D'], 'guvenlik'))
        self.assertTrue(adim.aciklama.startswith('Güvenlik: iki hücre arasında gidip geliyor'))
        p.ilerle('D')
        self.assertTrue(p.adim(a('B', 'K')).sor)  # sonraki kararı yine model verir

    def test_dort_hamlelik_donguyu_guvenlik_katmani_keser(self):
        # gerçek 3B model 2B değerlendirmede 4 ve 6 hamlelik kapalı dizileri üst üste tekrarladı
        harita = {(2, 2): a('K', 'D', 'B'), (2, 3): a('D', 'G'), (3, 3): a('G', 'B'), (3, 2): a('B', 'K')}
        p = Pilot(5, (2, 2), 'llm')
        for yon in 'KDGB' * 2:   # 2x2'lik kareyi iki kez döner
            self.assertTrue(p.adim(harita[p.hafiza.hucre]).sor)
            p.ilerle(yon)
        adim = p.adim(harita[(2, 2)])
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'guvenlik'))
        self.assertTrue(adim.aciklama.startswith('Güvenlik: aynı 4 hamlelik döngüyü tekrarlıyor'))

    def test_alti_hamlelik_dongu(self):
        # 2x3'lük halka: K, K, D, G, G, B ile başladığı hücreye döner
        harita = {(2, 2): a('K', 'D', 'B'), (2, 3): a('G', 'K'), (2, 4): a('G', 'D'),
                  (3, 4): a('B', 'G'), (3, 3): a('K', 'G'), (3, 2): a('K', 'B')}
        p = Pilot(5, (2, 2), 'llm')
        for yon in 'KKDGGB' * 2:
            self.assertTrue(p.adim(harita[p.hafiza.hucre]).sor)
            p.ilerle(yon)
        adim = p.adim(harita[(2, 2)])
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'guvenlik'))
        self.assertTrue(adim.aciklama.startswith('Güvenlik: aynı 6 hamlelik döngüyü tekrarlıyor'))

    def test_kapali_olmayan_tekrar_dongu_sayilmaz(self):
        # merdiven: D, K, D, K, ... tekrar ediyor ama hep yeni hücrelere gidiyor
        p = Pilot(5, (0, 0), 'llm')
        for yon in 'DK' * 4:
            self.assertTrue(p.adim(a('K', 'D', 'G', 'B')).sor)
            p.ilerle(yon)
        self.assertTrue(p.adim(a('K', 'D', 'G', 'B')).sor)

    def test_cikmazdan_donus_dongu_sayilmaz(self):
        p = Pilot(5, (2, 2), 'llm')
        for yon, acik in (('K', a('K', 'D')), ('G', a('G')), ('K', a('K', 'D'))):
            p.adim(acik)
            p.ilerle(yon)
        self.assertTrue(p.adim(a('G', 'D')).sor)  # K, G, K: üç hamle döngü değil

    def test_sahte_seciciyle_her_labirentten_cikar(self):
        for seed in range(1, 41):
            lab = L.Labirent(5, seed)
            self.assertIn('llm', surdur(Pilot(5, lab.baslangic, 'sahte'), lab, sahte_llm))


class KisitliVeKlasikTest(unittest.TestCase):
    def test_kisitlida_yalniz_tremaux_secimi_sorulur(self):
        p = Pilot(5, (2, 2), 'llm-kisitli')
        self.assertEqual(p.adim(a('K', 'D')).yonler, ['K', 'D'])
        p.ilerle('K')
        adim = p.adim(a('D', 'G'))
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['D'], 'otomatik'))

    def test_kisitlida_yedek_tremaux(self):
        p = Pilot(5, (2, 2), 'llm-kisitli')
        p.adim(a('K', 'D'))
        self.assertEqual(p.yedek()[0], 'K')

    def test_klasik_hic_sormaz_ve_cikar(self):
        for seed in range(1, 41):
            lab = L.Labirent(5, seed)
            kaynaklar = surdur(Pilot(5, lab.baslangic, 'klasik'), lab, ilk_secenek)
            self.assertNotIn('llm', kaynaklar)

    def test_demo_labirentinde_kisitli_mod_uc_kez_sorar(self):
        # Not tablosundaki gözlem: demo labirentinde 15 hamlenin 12'si otomatikti.
        lab = L.Labirent(5, 121)
        kisitli = surdur(Pilot(5, lab.baslangic, 'llm-kisitli'), lab, ilk_secenek)
        self.assertEqual((len(kisitli), kisitli.count('llm')), (15, 3))
        tam = surdur(Pilot(5, lab.baslangic, 'llm'), lab, sahte_llm)
        self.assertGreaterEqual(tam.count('llm') / len(tam), 0.7)

    def test_klasige_gec_yalniz_ilk_hamleden_once(self):
        p = Pilot(5, (2, 2), 'llm')
        p.klasige_gec()
        self.assertEqual(p.mod, 'klasik')
        self.assertEqual(p.adim(a('K', 'D')).kaynak, 'tremaux')
        p.ilerle('K')
        with self.assertRaises(RuntimeError):
            p.klasige_gec()

    def test_bilinmeyen_mod(self):
        with self.assertRaises(ValueError):
            Pilot(5, (2, 2), 'uydurma')


if __name__ == '__main__':
    unittest.main()
