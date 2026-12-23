import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402
from karar import SahteLLM, etiket  # noqa: E402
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


def yuru(test, p, harita, hamleler):
    """Pilotu verilen hamlelerle yürütür: sorulan adımda model o hamleyi seçer, sorulmayan
    adımda (otomatik yol) pilotun hamlesi beklenen hamle olmalı."""
    for yon in hamleler:
        adim = p.adim(harita[p.hafiza.hucre])
        if adim.sor:
            test.assertIn(yon, adim.yonler)
        else:
            test.assertEqual(adim.yonler, [yon])
        p.ilerle(yon)


def ic(hucre, n=5):
    """Hücrenin labirent içine bakan bütün tarafları açık (dışarı açılan taraf yok)."""
    return {y: L.icinde_mi(L.komsu(hucre, y), n) for y in 'KDGB'}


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
            # bütçeden sonra güvenlik katmanı sürer; son hamle çıkıştır (çıkış görülünce otomatik)
            self.assertEqual(kaynaklar[-1], 'otomatik')
            self.assertTrue(all(k == 'guvenlik' for k in kaynaklar[50:-1]))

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
        # gerçek 3B model 2B değerlendirmede 4 ve 6 hamlelik kapalı dizileri üst üste tekrarladı.
        # Her köşeden keşfedilmemiş bir yere kol var: kare boyunca her yön işe yarar, hiçbiri GEREKSİZ değil
        harita = {(2, 2): a('K', 'D', 'B'), (2, 3): a('D', 'G', 'K'), (3, 3): a('G', 'B', 'D'),
                  (3, 2): a('B', 'K', 'G')}
        p = Pilot(5, (2, 2), 'llm')
        yuru(self, p, harita, 'KDGB' * 2)   # 2x2'lik kareyi iki kez döner
        adim = p.adim(harita[(2, 2)])
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'guvenlik'))
        self.assertTrue(adim.aciklama.startswith('Güvenlik: aynı 4 hamlelik döngüyü tekrarlıyor'))

    def test_alti_hamlelik_dongu(self):
        # 2x3'lük halka: K, K, D, G, G, B ile başladığı hücreye döner; (2,3) ve (3,3)'ten dışa kol var
        harita = {(2, 2): a('K', 'D', 'B'), (2, 3): a('G', 'K', 'B'), (2, 4): a('G', 'D'),
                  (3, 4): a('B', 'G'), (3, 3): a('K', 'G', 'D'), (3, 2): a('K', 'B')}
        p = Pilot(5, (2, 2), 'llm')
        yuru(self, p, harita, 'KKDGGB' * 2)
        adim = p.adim(harita[(2, 2)])
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'guvenlik'))
        self.assertTrue(adim.aciklama.startswith('Güvenlik: aynı 6 hamlelik döngüyü tekrarlıyor'))

    def test_kapali_olmayan_tekrar_dongu_sayilmaz(self):
        # merdiven: D, K, D, K, ... tekrar ediyor ama hep yeni hücrelere gidiyor
        p = Pilot(5, (0, 0), 'llm')
        for yon in 'DK' * 4:
            self.assertTrue(p.adim(ic(p.hafiza.hucre)).sor)
            p.ilerle(yon)
        self.assertTrue(p.adim(ic(p.hafiza.hucre)).sor)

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


class YolTakibiTest(unittest.TestCase):
    """Çıkış görülünce çıkılır; model bilinen bir yönü seçince keşif noktasına sormadan gidilir."""

    # (2,1)'in doğusu ve (2,3)'ün batısı gidilmedi; kuzeyde (2,4)'te biten bir koridor
    KORIDOR = {(2, 1): a('K', 'D'), (2, 2): a('K', 'G'), (2, 3): a('K', 'G', 'B'), (2, 4): a('G')}

    def _cikmazdan_don(self, **kw):
        p = Pilot(5, (2, 1), 'llm', **kw)
        for yon in 'KKK':                      # model üç kez kuzeyi seçer
            self.assertTrue(p.adim(self.KORIDOR[p.hafiza.hucre]).sor)
            p.ilerle(yon)
        adim = p.adim(self.KORIDOR[(2, 4)])    # çıkmaz
        self.assertEqual((adim.sor, adim.kaynak), (False, 'otomatik'))
        p.ilerle('G')
        return p

    def test_cikis_gorulunce_sormadan_cikar(self):
        p = Pilot(5, (0, 2), 'llm')
        adim = p.adim(a('B', 'K', 'D'))        # batı dışarı açılıyor
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['B'], 'otomatik'))
        self.assertTrue(adim.aciklama.startswith('Çıkış görüldü'))

    def test_bilinen_yon_secilince_kesif_noktasina_sormadan_gider(self):
        p = self._cikmazdan_don()
        adim = p.adim(self.KORIDOR[(2, 3)])                  # kuzey GEREKSİZ, güney GEZİLDİ, batı YENİ
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['G', 'B'])
        p.ilerle('G')                                        # model güneyi seçer
        adim = p.adim(self.KORIDOR[(2, 2)])
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['G'], 'otomatik'))
        self.assertTrue(adim.aciklama.startswith('Seçilen'))
        p.ilerle('G')
        adim = p.adim(self.KORIDOR[(2, 1)])                  # keşif noktası: yeniden model seçer
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['K', 'D'])

    def test_yeni_yon_secilince_yol_tutulmaz(self):
        p = Pilot(5, (2, 2), 'llm')
        p.adim(a('K', 'D'))
        p.ilerle('K')
        self.assertEqual(p.rota, [])

    def test_olcum_yolla_uyusmazsa_yol_birakilir(self):
        p = self._cikmazdan_don()
        p.adim(self.KORIDOR[(2, 3)])
        p.ilerle('G')
        adim = p.adim(a('K', 'D'))             # (2,2)'de güney kapalı ölçüldü
        self.assertTrue(adim.sor)
        self.assertEqual(p.rota, [])

    def test_kapaliyken_eski_davranis(self):
        p = Pilot(5, (0, 2), 'llm', yol_takibi=False)
        self.assertTrue(p.adim(a('B', 'K', 'D')).sor)   # çıkışta da sorulur
        p = self._cikmazdan_don(yol_takibi=False)
        p.adim(self.KORIDOR[(2, 3)])
        p.ilerle('G')
        self.assertTrue(p.adim(self.KORIDOR[(2, 2)]).sor)


class GereksizYonTest(unittest.TestCase):
    """Tamamen gezilmiş (GEREKSİZ) yönler modele sunulmaz: o yönde çıkış olamaz."""

    # (2,1)'in doğusu gidilmedi; (2,3) çıkmaz
    HARITA = {(2, 1): a('K', 'D'), (2, 2): a('K', 'G'), (2, 3): a('G')}

    def _cikmazdan_don(self, **kw):
        p = Pilot(5, (2, 1), 'llm', **kw)
        yuru(self, p, self.HARITA, 'KKG')      # (2,1) ve (2,2)'de model kuzeyi seçer; (2,3) çıkmaz
        return p

    def test_tek_yon_kalinca_sormadan_gider(self):
        # laptopta model (0,3)'te bilinen çıkmaza ikinci kez girmişti; o yön artık sorulmaz
        p = self._cikmazdan_don()
        adim = p.adim(self.HARITA[(2, 2)])     # kuzey GEREKSİZ, güney GEZİLDİ
        self.assertEqual((adim.sor, adim.yonler, adim.kaynak), (False, ['G'], 'otomatik'))
        self.assertTrue(adim.aciklama.startswith('Öbür yönler tamamen gezildi'))

    def test_gereksiz_yon_seceneklerde_yok(self):
        harita = {(2, 2): a('K', 'D', 'G'), (2, 3): a('G')}
        p = Pilot(5, (2, 2), 'llm')
        yuru(self, p, harita, 'KG')            # kuzeydeki (2,3) çıkmaz
        adim = p.adim(harita[(2, 2)])
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['D', 'G'])
        self.assertIn('KUZEY', adim.aciklama)
        d = p.durum({y: 0.9 for y in 'KDGB'})
        self.assertEqual([s['yon'] for s in d['secenekler']], ['D', 'G'])

    def test_kapaliyken_gereksiz_de_sorulur(self):
        p = self._cikmazdan_don(gereksizi_ele=False)
        adim = p.adim(self.HARITA[(2, 2)])
        self.assertTrue(adim.sor)
        self.assertEqual(adim.yonler, ['K', 'G'])

    def test_sorulan_seceneklerde_gereksiz_yok(self):
        # geldiği yöne dönmeye çalışan kötü bir modelle bile 30 labirentte hiç GEREKSİZ sorulmaz
        for seed in range(1, 31):
            lab = L.Labirent(5, seed)
            p = Pilot(5, lab.baslangic, 'llm')
            for _ in range(300):
                adim = p.adim({y: lab.acik_mi(p.hafiza.hucre, y) for y in L.YONLER})
                if adim.sor:
                    etiketler = [etiket(s) for s in p.durum({y: 0.9 for y in L.YONLER})['secenekler']]
                    self.assertNotIn('GEREKSİZ', etiketler)
                p.ilerle(geldigi_yone_doner(p, adim) if adim.sor else adim.yonler[0])
                if p.hafiza.bitti:
                    break
            self.assertTrue(p.hafiza.bitti)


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
