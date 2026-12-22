import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import algi as G  # noqa: E402
from karar import kullanici_mesaji  # noqa: E402
from tremaux import Tremaux  # noqa: E402


class SensordenYoneTest(unittest.TestCase):
    def test_yaw_sifirda_sensorler_pusula_yonlerine(self):
        # Webots'ta ölçüldü (seed 7, başlangıç hücresi): front=doğu, left=kuzey, back=batı, right=güney
        self.assertEqual(G.sensorden_yone({'front': 280, 'left': 1480, 'back': 280, 'right': 880}),
                         {'D': 0.28, 'K': 1.48, 'B': 0.28, 'G': 0.88})


class AcikYonlerTest(unittest.TestCase):
    def test_hucre_merkezinde(self):
        acik = G.acik_yonler({'D': 0.28, 'K': 1.48, 'B': 0.28, 'G': 0.88}, (0.0, 0.0), (2, 2), 5, 0.6)
        self.assertEqual(acik, {'D': False, 'K': True, 'B': False, 'G': True})

    def test_kayik_konumda_esik_konuma_gore_duzelir(self):
        # Batıya 0,2 m kaymış drone doğu duvarını 0,48 m'de görür; sabit 0,45 m eşiği "açık" derdi.
        acik = G.acik_yonler({'D': 0.48, 'K': 1.48, 'B': 0.08, 'G': 0.88}, (-0.2, 0.0), (2, 2), 5, 0.6)
        self.assertEqual(acik, {'D': False, 'K': True, 'B': False, 'G': True})

    def test_sensor_ust_siniri_acik_sayilir(self):
        acik = G.acik_yonler({'D': 2.0, 'K': 2.0, 'B': 2.0, 'G': 2.0}, (1.2, 1.2), (4, 4), 5, 0.6)
        self.assertTrue(all(acik.values()))


class DisDuvaraTest(unittest.TestCase):
    def test_her_yon(self):
        self.assertEqual([G.dis_duvara((1, 3), y, 5) for y in 'KDGB'], [1, 3, 3, 1])


class DurumOlusturTest(unittest.TestCase):
    def test_llm_durumu(self):
        t = Tremaux(5, (2, 2))
        t.gozlem({'K': True, 'D': True, 'G': False, 'B': False})
        sec = t.secenekler()
        d = G.durum_olustur(t, sec.izinli, {'K': 1.48, 'D': 0.88, 'G': 0.28, 'B': 0.28}, 5)
        self.assertEqual((d['hucre'], d['n'], d['ziyaret_sayisi']), ((2, 2), 5, 1))
        self.assertEqual(d['secenekler'], [
            {'yon': 'K', 'komsu_ziyaret': 0, 'koridor_m': 1.48, 'dis_duvar': 2,
             'cikis': False, 'gecis': 0, 'geldigi': False, 'kesif': 1, 'bilinen_cikis': None},
            {'yon': 'D', 'komsu_ziyaret': 0, 'koridor_m': 0.88, 'dis_duvar': 2,
             'cikis': False, 'gecis': 0, 'geldigi': False, 'kesif': 1, 'bilinen_cikis': None},
        ])
        self.assertEqual(d['son_hamleler'], [])
        self.assertIn('KUZEY', kullanici_mesaji(d))

    def test_cikis_gecis_ve_geldigi_yon(self):
        t = Tremaux(5, (3, 2))
        t.gozlem({'K': False, 'D': True, 'G': False, 'B': False})
        t.ilerle('D', serbest=True)
        t.gozlem({'K': False, 'D': True, 'G': False, 'B': True})  # (4,2): doğusu labirentin dışı
        d = G.durum_olustur(t, ['D', 'B'], {'D': 2.0, 'B': 0.88, 'K': 0.28, 'G': 0.28}, 5)
        self.assertEqual(d['secenekler'], [
            {'yon': 'D', 'komsu_ziyaret': 0, 'koridor_m': 2.0, 'dis_duvar': 0,
             'cikis': True, 'gecis': 0, 'geldigi': False, 'kesif': None, 'bilinen_cikis': 1},
            {'yon': 'B', 'komsu_ziyaret': 1, 'koridor_m': 0.88, 'dis_duvar': 4,
             'cikis': False, 'gecis': 1, 'geldigi': True, 'kesif': None, 'bilinen_cikis': None},
        ])

    def test_son_hamleler_en_fazla_dort(self):
        # 2x2'lik kapalı döngü: (2,2) -> (2,3) -> (3,3) -> (3,2) -> (2,2) ...
        acik = {(2, 2): {'K': True, 'D': True, 'G': False, 'B': False},
                (2, 3): {'K': False, 'D': True, 'G': True, 'B': False},
                (3, 3): {'K': False, 'D': False, 'G': True, 'B': True},
                (3, 2): {'K': True, 'D': False, 'G': False, 'B': True}}
        t = Tremaux(5, (2, 2))
        for _ in range(6):
            t.gozlem(acik[t.hucre])
            t.ilerle(t.secenekler().izinli[0])
        t.gozlem(acik[t.hucre])
        d = G.durum_olustur(t, t.secenekler().izinli, {y: 0.9 for y in 'KDGB'}, 5)
        self.assertEqual(len(t.hamleler), 6)
        self.assertEqual(d['son_hamleler'], t.hamleler[-4:])


if __name__ == '__main__':
    unittest.main()
