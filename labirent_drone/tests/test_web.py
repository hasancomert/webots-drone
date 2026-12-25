"""Web sürümü (labirent_drone/web): JavaScript'e taşınan karar kodu Python'dakiyle aynı mı?

web/test/iz.mjs verilen labirentleri JavaScript'teki Pilot ile çözer ve her adımı yazar: sorulan
seçenekler, otomatik hamlenin kaynağı ve açıklaması, modele giden istek gövdesi (sistem mesajı,
istem, JSON şeması). Aynı labirentler burada Python'daki Pilot ile çözülür; iki iz birebir aynı
olmalı. Seçimi model yerine sabit kurallar yapar (ilk, son, sıralı, güvenlik kuralı), böylece
modelin gezilmiş yönleri seçtiği durumlar (yol takibi, döngü koruması, bütçe) da denenir.

Node yoksa bu testler atlanır.
"""
import json
import shutil
import socket
import subprocess
import sys
import time
import unittest
import urllib.request
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402
from karar import OllamaIstemcisi, hucre_etiketleri, kullanici_mesaji, sistem_mesaji  # noqa: E402
from pilot import Pilot  # noqa: E402

NODE = shutil.which('node')
WEB = KOK / 'web'
SECICILER = ('ilk', 'son', 'sirali', 'kural', 'geri')


def secim(secici, pilot, adim, k):
    """Modelin yerine seçen sabit kural. web/test/iz.mjs'teki secim() ile aynı olmalı."""
    yonler = adim.yonler
    if secici == 'ilk':
        return yonler[0]
    if secici == 'son':
        return yonler[-1]
    if secici == 'sirali':
        return yonler[(7 * k + 3) % len(yonler)]
    if secici == 'kural':
        return pilot.yedek()[0]
    if secici == 'geri':  # geldiği yön sorulduysa hep onu seçer: gidip gelme ve bütçe denenir
        gelinen = pilot.hafiza.gelinen
        return gelinen if gelinen in yonler else yonler[-1]
    raise ValueError(secici)


def python_izi(d):
    n = d['n']
    acik = {tuple(map(int, k.split(','))): v for k, v in d['acik'].items()}
    pilot = Pilot(n, tuple(d['baslangic']), d['mod'])
    istemci = OllamaIstemcisi('m')
    sistem = sistem_mesaji(n)
    adimlar, k, hata = [], 0, None
    for _ in range(d['hamle_siniri']):
        hucre = pilot.hafiza.hucre
        try:
            adim = pilot.adim(acik[hucre])
        except RuntimeError as e:
            hata = str(e)
            break
        kayit = {'hucre': list(hucre), 'sor': adim.sor, 'yonler': list(adim.yonler),
                 'kaynak': adim.kaynak, 'aciklama': adim.aciklama}
        if adim.sor:
            durum = pilot.durum({y: 0.0 for y in L.YONLER})
            kayit['govde'] = istemci.istek_govdesi(sistem, kullanici_mesaji(durum), adim.yonler,
                                                   hucre_etiketleri(durum))
            yon = secim(d['secici'], pilot, adim, k)
            k += 1
        else:
            yon = adim.yonler[0]
        kayit['yon'] = yon
        adimlar.append(kayit)
        pilot.ilerle(yon)
        if pilot.hafiza.bitti:
            break
    return {'adimlar': adimlar, 'bitti': pilot.hafiza.bitti, 'hata': hata}


def durumlar():
    sonuc = []
    for n in (4, 5, 6):
        for seed in range(1, 26):
            for dongu in (2, 8):
                lab = L.Labirent(n, seed, dongu=dongu)
                acik = {f'{i},{j}': {y: lab.acik_mi((i, j), y) for y in L.YONLER}
                        for i in range(n) for j in range(n)}
                ortak = {'n': n, 'baslangic': list(lab.baslangic), 'acik': acik, 'hamle_siniri': 20 * n * n}
                for secici in SECICILER:
                    sonuc.append({'ad': f'n{n} seed {seed} döngü {dongu} llm {secici}', 'mod': 'llm',
                                  'secici': secici, **ortak})
                sonuc.append({'ad': f'n{n} seed {seed} döngü {dongu} klasik', 'mod': 'klasik',
                              'secici': 'ilk', **ortak})
    return sonuc


def js_izleri(girdi):
    cikti = subprocess.run([NODE, str(WEB / 'test' / 'iz.mjs')], input=json.dumps({'durumlar': girdi}),
                           capture_output=True, text=True, timeout=300)
    if cikti.returncode != 0:
        raise AssertionError(cikti.stderr[-3000:])
    return json.loads(cikti.stdout)


@unittest.skipUnless(NODE, 'node bulunamadı')
class WebPariteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.girdi = durumlar()
        cls.python = [python_izi(d) for d in cls.girdi]
        cls.js = js_izleri(cls.girdi)

    def test_her_labirentte_ayni_iz(self):
        self.assertEqual(len(self.js), len(self.girdi))
        farkli = [d['ad'] for d, p, j in zip(self.girdi, self.python, self.js) if p != j]
        if farkli:
            ilk = farkli[0]
            i = [d['ad'] for d in self.girdi].index(ilk)
            p, j = self.python[i], self.js[i]
            adim = next((k for k, (a, b) in enumerate(zip(p['adimlar'], j['adimlar'])) if a != b),
                        min(len(p['adimlar']), len(j['adimlar'])))
            self.fail(f'{len(farkli)} durumda iz farklı; ilki "{ilk}", adım {adim}:\n'
                      f'python: {p["adimlar"][adim:adim + 1]} bitti={p["bitti"]} hata={p["hata"]}\n'
                      f'js:     {j["adimlar"][adim:adim + 1]} bitti={j["bitti"]} hata={j["hata"]}')

    def test_karsilastirma_butun_durumlari_kapsar(self):
        """İzlerde pilot.py'nin bütün dalları var: aynılık boş bir karşılaştırma olmasın."""
        aciklamalar = Counter()
        for iz in self.python:
            for a in iz['adimlar']:
                metin = a['aciklama']
                for parca in ('Çıkış görüldü', 'bütçe doldu', 'Seçilen keşfedilmemiş', 'Çıkmaz: tek açık yön',
                              'tek yön kaldı', 'iki hücre arasında', 'hamlelik döngüyü', 'sorulmadı',
                              'bütün açık yönler', 'Trémaux: ilk izinli', 'Döngü kapandı', 'Çıkmaz: geri dön',
                              'En az geçilen', 'Kavşak'):
                    if parca in metin:
                        aciklamalar[parca] += 1
        eksik = [p for p in ('Çıkış görüldü', 'bütçe doldu', 'Seçilen keşfedilmemiş', 'Çıkmaz: tek açık yön',
                             'tek yön kaldı', 'iki hücre arasında', 'hamlelik döngüyü', 'sorulmadı',
                             'bütün açık yönler', 'Trémaux: ilk izinli', 'Döngü kapandı', 'Çıkmaz: geri dön')
                 if not aciklamalar[p]]
        self.assertEqual(eksik, [], dict(aciklamalar))
        self.assertTrue(all(iz['bitti'] for iz in self.python), 'her labirentten çıkılmalı')


@unittest.skipUnless(NODE, 'node bulunamadı')
class WebBirimTest(unittest.TestCase):
    def test_node_testleri_gecer(self):
        dosyalar = sorted(str(p.relative_to(WEB)) for p in (WEB / 'test').glob('*.test.mjs'))
        self.assertTrue(dosyalar)
        cikti = subprocess.run([NODE, '--test', *dosyalar], cwd=WEB, capture_output=True, text=True, timeout=300)
        self.assertEqual(cikti.returncode, 0, cikti.stdout[-4000:] + cikti.stderr[-2000:])


class SunucuTest(unittest.TestCase):
    """web/sunucu.py siteyi localhost'tan doğru MIME türleriyle sunar (ES modülleri için şart)."""

    def test_sayfa_ve_moduller_dogru_turle_gelir(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        surec = subprocess.Popen([sys.executable, str(WEB / 'sunucu.py'), '--port', str(port), '--tarayici-acma'],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            adres = f'http://127.0.0.1:{port}/'
            for _ in range(50):
                try:
                    urllib.request.urlopen(adres, timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.1)
            with urllib.request.urlopen(adres, timeout=5) as c:
                self.assertIn('text/html', c.headers['Content-Type'])
                self.assertIn('<title>', c.read().decode('utf-8'))
            with urllib.request.urlopen(adres + 'cekirdek.js', timeout=5) as c:
                self.assertEqual(c.headers['Content-Type'].split(';')[0], 'text/javascript')
            with urllib.request.urlopen(adres + 'stil.css', timeout=5) as c:
                self.assertEqual(c.headers['Content-Type'].split(';')[0], 'text/css')
        finally:
            surec.terminate()
            surec.wait(timeout=5)
            surec.stdout.close()


if __name__ == '__main__':
    unittest.main()
