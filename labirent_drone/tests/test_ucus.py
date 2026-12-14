import math
import sys
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import ucus as U  # noqa: E402


class GovdeHiziTest(unittest.TestCase):
    def test_yaw_sifirken_dunya_ve_govde_ayni(self):
        ileri, yan = U.govde_hizi(0.3, -0.2, 0.0)
        self.assertAlmostEqual(ileri, 0.3)
        self.assertAlmostEqual(yan, -0.2)

    def test_burun_kuzeydeyken_kuzey_ileri_dogu_sag(self):
        ileri, yan = U.govde_hizi(0.0, 1.0, math.pi / 2)
        self.assertAlmostEqual(ileri, 1.0)
        self.assertAlmostEqual(yan, 0.0)
        ileri, yan = U.govde_hizi(1.0, 0.0, math.pi / 2)
        self.assertAlmostEqual(ileri, 0.0)
        self.assertAlmostEqual(yan, -1.0)


class HedefHiziTest(unittest.TestCase):
    def test_uzak_hedefte_vmax_ile_kirpilir(self):
        vx, vy = U.hedef_hizi((0.0, 0.0), (2.0, 0.0))
        self.assertAlmostEqual(vx, 0.5)
        self.assertAlmostEqual(vy, 0.0)

    def test_capraz_hedefte_norm_vmax_yon_korunur(self):
        vx, vy = U.hedef_hizi((0.0, 0.0), (3.0, 4.0), kp=1.5, vmax=0.4)
        self.assertAlmostEqual(math.hypot(vx, vy), 0.4)
        self.assertAlmostEqual(vy / vx, 4 / 3)

    def test_yakin_hedefte_orantili(self):
        vx, vy = U.hedef_hizi((1.0, 1.0), (1.1, 0.9))
        self.assertAlmostEqual(vx, 0.15)
        self.assertAlmostEqual(vy, -0.15)

    def test_hedefteyken_sifir(self):
        self.assertEqual(U.hedef_hizi((0.2, 0.2), (0.2, 0.2)), (0.0, 0.0))


class YawHiziTest(unittest.TestCase):
    def test_orantili(self):
        self.assertAlmostEqual(U.yaw_hizi(0.1), -0.2)

    def test_kisa_yoldan_doner(self):
        # 3.0'dan -3.0'a: ham hata -6.0, sarılınca +0.283 (pozitif yönde kısa yol)
        self.assertAlmostEqual(U.yaw_hizi(3.0, hedef=-3.0, kp=1.0), 2 * math.pi - 6.0)

    def test_sinirlanir(self):
        self.assertAlmostEqual(U.yaw_hizi(-1.5), 1.0)
        self.assertAlmostEqual(U.yaw_hizi(1.5), -1.0)


class VardiMiTest(unittest.TestCase):
    def test_yakin_ve_yavas(self):
        self.assertTrue(U.vardi_mi((0.01, -0.02), (0.0, 0.0), (0.03, 0.0)))

    def test_yakin_ama_hizli(self):
        self.assertFalse(U.vardi_mi((0.0, 0.0), (0.0, 0.0), (0.1, 0.0)))

    def test_yavas_ama_uzak(self):
        self.assertFalse(U.vardi_mi((0.06, 0.0), (0.0, 0.0), (0.0, 0.0)))


if __name__ == '__main__':
    unittest.main()
