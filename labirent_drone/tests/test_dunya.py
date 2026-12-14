import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(KOK / 'tools'))

import dunya_uret as D  # noqa: E402
import labirent as L  # noqa: E402

DUVAR = re.compile(r'Solid \{\s*translation (\S+) (\S+) (\S+)(.*?)name "(duvar_(\d+)_(\d+)_([KDGB]))"', re.S)
SAYI = r'(-?[\d.]+(?:e-?\d+)?)'


def drone_blogu(metin):
    m = re.search(r'^Crazyflie \{\n(.*?)^\}', metin, re.S | re.M)
    assert m, 'Crazyflie düğümü yok'
    return m.group(1)


def controller_argumanlari(metin):
    m = re.search(r'controllerArgs \[(.*?)\]', drone_blogu(metin), re.S)
    return re.findall(r'"([^"]*)"', m.group(1)) if m else []


class DunyaMetniTest(unittest.TestCase):
    def setUp(self):
        self.lab = L.Labirent(5, seed=7, dongu=2)
        self.metin = D.dunya_metni(self.lab)

    def test_baslik_ve_protolar(self):
        self.assertTrue(self.metin.startswith('#VRML_SIM R2023b utf8\n'))
        for proto in ('Crazyflie.proto', 'TexturedBackground.proto',
                      'TexturedBackgroundLight.proto', 'Floor.proto'):
            self.assertRegex(self.metin, r'EXTERNPROTO "https://raw\.githubusercontent\.com/cyberbotics/'
                                         r'webots/R2023b/projects/\S+/' + re.escape(proto) + '"')

    def test_her_kapali_kenar_icin_bir_duvar_solidi(self):
        duvarlar = DUVAR.findall(self.metin)
        self.assertEqual(len(duvarlar), len(self.lab.kapali_kenarlar()))
        beklenen = {f'duvar_{c[0]}_{c[1]}_{y}' for c, y in self.lab.kapali_kenarlar()}
        self.assertEqual({d[4] for d in duvarlar}, beklenen)

    def test_duvarlar_kenarin_ortasinda_ve_dogru_eksende(self):
        boy, h = 0.6, 0.5
        for x, y, z, govde, _, i, j, yon in DUVAR.findall(self.metin):
            cx, cy = L.hucre_merkezi((int(i), int(j)), 5, boy)
            dx, dy = L.ADIM[yon]
            self.assertAlmostEqual(float(x), cx + dx * boy / 2, places=4)
            self.assertAlmostEqual(float(y), cy + dy * boy / 2, places=4)
            self.assertAlmostEqual(float(z), h / 2, places=4)
            sx, sy, sz = map(float, re.search(r'Box \{\s*size ' + ' '.join([SAYI] * 3), govde).groups())
            uzun, kisa = (sx, sy) if yon in ('K', 'G') else (sy, sx)
            self.assertGreater(uzun, 0.5)
            self.assertLess(kisa, 0.1)
            self.assertAlmostEqual(sz, h, places=4)
            self.assertIn('boundingObject', govde)

    def test_isimler_benzersiz(self):
        isimler = re.findall(r'\bname "([^"]+)"', self.metin)
        self.assertEqual(len(isimler), len(set(isimler)))

    def test_drone_baslangic_hucresinin_merkezinde(self):
        x, y, z = map(float, re.search(r'translation ' + ' '.join([SAYI] * 3), drone_blogu(self.metin)).groups())
        bx, by = L.hucre_merkezi(self.lab.baslangic, 5, 0.6)
        self.assertAlmostEqual(x, bx, places=4)
        self.assertAlmostEqual(y, by, places=4)
        self.assertLess(z, 0.05)

    def test_drone_supervisor_ve_controller(self):
        blok = drone_blogu(self.metin)
        self.assertIn('supervisor TRUE', blok)
        self.assertIn('controller "labirent_drone"', blok)

    def test_controller_argumanlari_olculeri_tasir(self):
        argumanlar = controller_argumanlari(self.metin)
        for beklenen in ('--n=5', '--boy=0.6', '--irtifa=0.3'):
            self.assertIn(beklenen, argumanlar)

    def test_ek_ayarlar_sona_eklenir(self):
        metin = D.dunya_metni(self.lab, ayarlar=['--mod=llm', '--model=qwen2.5:3b'])
        self.assertEqual(controller_argumanlari(metin)[-2:], ['--mod=llm', '--model=qwen2.5:3b'])

    def test_cikis_isareti_disarida_cikis_tarafinda(self):
        m = re.search(r'DEF CIKIS_ISARETI Pose \{\s*translation ' + ' '.join([SAYI] * 3), self.metin)
        self.assertIsNotNone(m)
        x, y = float(m.group(1)), float(m.group(2))
        hucre, yon = self.lab.cikis
        disari = L.komsu(hucre, yon)
        self.assertFalse(L.icinde_mi(disari, 5))
        ex, ey = L.hucre_merkezi(disari, 5, 0.6)
        self.assertAlmostEqual(x, ex, places=4)
        self.assertAlmostEqual(y, ey, places=4)
        self.assertGreater(max(abs(x), abs(y)), 5 * 0.6 / 2)

    def test_farkli_olculer(self):
        lab = L.Labirent(4, seed=3, dongu=0)
        metin = D.dunya_metni(lab, boy=0.5, duvar_h=0.4, irtifa=0.25)
        self.assertEqual(len(DUVAR.findall(metin)), len(lab.kapali_kenarlar()))
        for beklenen in ('--n=4', '--boy=0.5', '--irtifa=0.25'):
            self.assertIn(beklenen, controller_argumanlari(metin))


class KomutSatiriTest(unittest.TestCase):
    def test_dosyayi_utf8_yazar_ve_ayarlari_tasir(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti = Path(tmp) / 'alt' / 'x.wbt'
            sonuc = subprocess.run(
                [sys.executable, str(KOK / 'tools' / 'dunya_uret.py'), '--n', '5', '--seed', '7',
                 '--cikti', str(cikti), '--mod', 'llm', '--model', 'qwen2.5:3b'],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(sonuc.returncode, 0, sonuc.stderr)
            metin = cikti.read_bytes().decode('utf-8')
            self.assertNotIn('\r\n', metin)
            self.assertEqual(metin, D.dunya_metni(L.Labirent(5, seed=7, dongu=2),
                                                  ayarlar=['--mod=llm', '--model=qwen2.5:3b']))

    def test_gecersiz_mod_reddedilir(self):
        sonuc = subprocess.run(
            [sys.executable, str(KOK / 'tools' / 'dunya_uret.py'), '--seed', '1', '--mod', 'uydurma'],
            capture_output=True, text=True, timeout=60)
        self.assertNotEqual(sonuc.returncode, 0)


if __name__ == '__main__':
    unittest.main()
