import math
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


def dondur(eksen, aci, v):
    """Eksen-açı dönüşü (Rodrigues)."""
    c, s = math.cos(aci), math.sin(aci)
    kx = (eksen[1] * v[2] - eksen[2] * v[1], eksen[2] * v[0] - eksen[0] * v[2], eksen[0] * v[1] - eksen[1] * v[0])
    kv = sum(eksen[i] * v[i] for i in range(3))
    return tuple(v[i] * c + kx[i] * s + eksen[i] * kv * (1 - c) for i in range(3))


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

    def test_kamera_yarim_hucre_kuzeye_62_derece_egimle_bakar(self):
        m = re.search(r'Viewpoint \{\s*orientation ' + ' '.join([SAYI] * 4) + r'\s*position '
                      + ' '.join([SAYI] * 3) + r'\s*fieldOfView ' + SAYI, self.metin)
        self.assertIsNotNone(m)
        ux, uy, uz, aci, px, py, pz, gorus = map(float, m.groups())
        ileri = dondur((ux, uy, uz), aci, (1, 0, 0))
        t = -pz / ileri[2]
        # dünya dosyası 4 basamak yazar; ~9 m uzaklıkta bu, nişanda ~1 mm sapma demek
        self.assertAlmostEqual(px + t * ileri[0], 0.0, delta=0.005)
        self.assertAlmostEqual(py + t * ileri[1], 0.3, delta=0.005)
        self.assertAlmostEqual(math.degrees(math.asin(-ileri[2])), 62, places=1)
        self.assertAlmostEqual(dondur((ux, uy, uz), aci, (0, 1, 0))[2], 0.0, places=3)  # ufuk yatay
        self.assertAlmostEqual(gorus, 0.95)

    def test_kameranin_gordugu_her_yer_zemin(self):
        """Üst banttaki yazılar hep açık renk zeminin üstüne düşsün (arka plan dokusu
        makineden makineye değişir; konteynerde koyu griydi, yazı okunmuyordu)."""
        for lab, boy in ((self.lab, 0.6), (L.Labirent(4, seed=3, dongu=0), 0.5)):
            metin = D.dunya_metni(lab, boy=boy)
            m = re.search(r'Viewpoint \{\s*orientation ' + ' '.join([SAYI] * 4) + r'\s*position '
                          + ' '.join([SAYI] * 3) + r'\s*fieldOfView ' + SAYI, metin)
            ux, uy, uz, aci, px, py, pz, gorus = map(float, m.groups())
            zemin = re.search(r'^Floor \{\s*size ' + SAYI + ' ' + SAYI, metin, re.M)
            yari = min(float(zemin.group(1)), float(zemin.group(2))) / 2
            ileri, sol, ust = (dondur((ux, uy, uz), aci, e) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
            tan = math.tan(gorus / 2)
            for oran in (0.8, 1.0, 1.33, 1.6, 1.78, 2.0, 2.4):  # pencere en/boy
                # fieldOfView geniş pencerede yatay, dar pencerede dikey açıdır
                th, tv = (tan, tan / oran) if oran >= 1 else (tan * oran, tan)
                for a in (-1, 1):
                    for b in (-1, 1):
                        d = [ileri[i] + a * th * sol[i] + b * tv * ust[i] for i in range(3)]
                        self.assertLess(d[2], 0, f'köşe ışını ufkun üstünde (oran {oran})')
                        t = -pz / d[2]
                        x, y = px + t * d[0], py + t * d[1]
                        self.assertLess(max(abs(x), abs(y)), yari - 0.5,
                                        f'{lab.n}x{lab.n}, oran {oran}: köşe ({x:.1f}, {y:.1f}) zeminin dışında')

    def test_drone_isareti_baslangic_merkezinde(self):
        m = re.search(r'DEF DRONE_ISARETI Pose \{\s*translation ' + ' '.join([SAYI] * 3), self.metin)
        self.assertIsNotNone(m)
        bx, by = L.hucre_merkezi(self.lab.baslangic, 5, 0.6)
        self.assertAlmostEqual(float(m.group(1)), bx, places=4)
        self.assertAlmostEqual(float(m.group(2)), by, places=4)
        self.assertLess(float(m.group(3)), 0.02)

    def test_golgeler_kisa_ve_kameradan_uzaga(self):
        # arka plan ışığı gölge düşürmez; gölgeyi neredeyse tepeden gelen, kuzeye (kameradan
        # uzağa) vuran ana ışık düşürür: duvarların kameraya bakan yüzü aydınlık kalır
        self.assertRegex(self.metin, r'TexturedBackgroundLight \{[^}]*castShadows FALSE')
        m = re.search(r'DEF ANA_ISIK DirectionalLight \{[^}]*direction ' + ' '.join([SAYI] * 3)
                      + r'[^}]*castShadows TRUE', self.metin)
        self.assertIsNotNone(m)
        x, y, z = map(float, m.groups())
        self.assertGreater(y, 0)                                       # kuzeye
        self.assertGreater(math.degrees(math.atan2(-z, math.hypot(x, y))), 60)  # dik

    def test_labirent_tabani_ve_hucre_izgarasi(self):
        m = re.search(r'DEF TABAN Pose \{(.*?)\n\}', self.metin, re.S)
        self.assertIsNotNone(m)
        cizgiler = re.findall(r'Box \{ size ' + ' '.join([SAYI] * 3), m.group(1))
        self.assertEqual(len(cizgiler), 1 + 2 * (5 - 1))  # taban + iç hücre çizgileri
        self.assertNotIn('boundingObject', m.group(1))      # yalnız görsel

    def test_drone_halkasi_yalniz_gorsel(self):
        blok = drone_blogu(self.metin)
        m = re.search(r'extensionSlot \[(.*)\]', blok, re.S)
        self.assertIsNotNone(m)
        self.assertIn('DEF HALKA', m.group(1))
        self.assertNotIn('boundingObject', m.group(1))      # sensörler ve fizik görmez
        self.assertNotIn('Physics', m.group(1))

    def test_duvarin_ustunde_acik_renk_baslik(self):
        govde = DUVAR.search(self.metin).group(4)
        self.assertIn('DEF DUVAR_UST', govde)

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

    def test_kamera_kutusunu_gizleyen_wbproj_yazar_ama_var_olani_ezmez(self):
        with tempfile.TemporaryDirectory() as tmp:
            arac = [sys.executable, str(KOK / 'tools' / 'dunya_uret.py'), '--seed', '3']
            subprocess.run(arac + ['--cikti', str(Path(tmp) / 'a.wbt')], check=True, capture_output=True, timeout=60)
            proje = (Path(tmp) / '.a.wbproj').read_text(encoding='utf-8')
            self.assertTrue(proje.startswith('Webots Project File version R2023b\n'))
            self.assertIn('renderingDevicePerspectives: Crazyflie:camera;0;1;0;0\n', proje)
            (Path(tmp) / '.b.wbproj').write_text('kullanicinin duzeni', encoding='utf-8')
            subprocess.run(arac + ['--cikti', str(Path(tmp) / 'b.wbt')], check=True, capture_output=True, timeout=60)
            self.assertEqual((Path(tmp) / '.b.wbproj').read_text(encoding='utf-8'), 'kullanicinin duzeni')

    def test_demo_dunyalari_ureticiyle_guncel(self):
        """worlds/demo.wbt ve yedek.wbt, üreticinin bugünkü çıktısıyla aynı olmalı
        (üretici değişip dünyalar yeniden üretilmezse demo eski dünyayla açılır)."""
        for ad, seed in (('demo', 121), ('yedek', 123)):
            beklenen = D.dunya_metni(L.Labirent(5, seed, 2), ayarlar=['--mod=llm', '--model=qwen2.5:3b'])
            dosya = KOK / 'worlds' / f'{ad}.wbt'
            self.assertEqual(dosya.read_bytes().decode('utf-8'), beklenen, f'{ad}.wbt eski: tools/dunya_uret.py ile yeniden üretin')
            # Webots kapanışta .wbproj'a pencere düzenini ekler; kamera kutusunu gizleyen satır kalmalı
            proje = (KOK / 'worlds' / f'.{ad}.wbproj').read_text(encoding='utf-8')
            self.assertIn('renderingDevicePerspectives: Crazyflie:camera;0;1;0;0', proje.splitlines())

    def test_gecersiz_mod_reddedilir(self):
        sonuc = subprocess.run(
            [sys.executable, str(KOK / 'tools' / 'dunya_uret.py'), '--seed', '1', '--mod', 'uydurma'],
            capture_output=True, text=True, timeout=60)
        self.assertNotEqual(sonuc.returncode, 0)


if __name__ == '__main__':
    unittest.main()
