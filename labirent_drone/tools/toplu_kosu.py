"""Görüntüsüz toplu koşu: drone birçok labirentte çıkışı buluyor mu?

Kullanım (labirent_drone klasöründen):
    python tools/toplu_kosu.py --seedler 1-10 --modlar klasik,sahte [--paralel 2]
                               [--cikti sonuclar/toplu.csv] [--ham klasor] [--goruntu klasor] [--gercek-zaman]

Modlar: llm, llm-kisitli, sahte, klasik (controllers/labirent_drone/pilot.py).
LLM modlarında model LABIRENT_MODEL, süre sınırı LABIRENT_SURE ortam
değişkeninden okunur.

Her koşu için geçici bir Webots projesi kurulur (controller kopyası ve üretilen
dünya). Webots --batch --mode=fast --no-rendering ile açılır; controller bitince
sonucu JSON'a yazar ve Webots'u kapatır (LABIRENT_CIK=1). Hızlı modda LLM
düşünürken simülasyon durur (LABIRENT_DURAKLAT=1); düşünme süresi uçuş süresine
karışmaz. Linux'ta görüntü sunucusu yoksa xvfb-run kullanılır. --goruntu
verilirse görüntü işlenir ve 2 saniyede bir ekran görüntüsü o klasöre
kopyalanır. --ham verilirse her koşunun bütün kararları (LLM'e giden mesaj ve
ham cevap dahil) o klasöre s<seed>_<mod>.json olarak kopyalanır.
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dunya_uret import dunya_metni, dunya_yaz  # noqa: E402
from labirent import Labirent  # noqa: E402

ALANLAR = ['seed', 'mod', 'model', 'basari', 'neden', 'ucus_sn', 'sure_sn', 'dusunme_sn', 'hamle', 'en_kisa',
           'ziyaret', 'llm', 'yedek', 'guvenlik', 'tremaux', 'otomatik', 'hamleler', 'duvar_saati_sn']


def seed_listesi(metin):
    """'1-10' ya da '1,4,7' ya da karışık: '1-3,9'."""
    seedler = []
    for parca in metin.split(','):
        if '-' in parca:
            a, b = parca.split('-')
            seedler.extend(range(int(a), int(b) + 1))
        elif parca.strip():
            seedler.append(int(parca))
    return seedler


def webots_bul(verilen=None):
    adaylar = [Path(verilen)] if verilen else []
    ev = os.environ.get('WEBOTS_HOME')
    if ev:
        adaylar += [Path(ev) / 'msys64' / 'mingw64' / 'bin' / 'webots.exe', Path(ev) / 'webots']
    adaylar += [Path(r'C:\Program Files\Webots\msys64\mingw64\bin\webots.exe'),
                Path('/usr/local/webots/webots'), Path('/opt/webots/webots')]
    bulunan = shutil.which('webots')
    if bulunan:
        adaylar.append(Path(bulunan))
    for aday in adaylar:
        if aday.is_file():
            return aday
    raise FileNotFoundError('Webots bulunamadı; --webots ile yolunu verin')


def kos(webots, seed, mod, n, dongu, zaman_asimi, goruntu, gercek_zaman, sakla, ham=None):
    gecici = Path(tempfile.mkdtemp(prefix=f'labirent_s{seed}_{mod}_'))
    try:
        shutil.copytree(PROJE / 'controllers' / 'labirent_drone', gecici / 'controllers' / 'labirent_drone',
                        ignore=shutil.ignore_patterns('__pycache__'))
        lab = Labirent(n, seed, dongu)
        dunya = gecici / 'worlds' / f's{seed}.wbt'
        dunya_yaz(dunya, dunya_metni(lab))
        sonuc_yolu = gecici / 'sonuc.json'
        env = dict(os.environ, LABIRENT_MOD=mod, LABIRENT_CIK='1', LABIRENT_SONUC=str(sonuc_yolu))
        if not gercek_zaman:
            env['LABIRENT_DURAKLAT'] = '1'
        env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env.get('PATH', '')
        if os.name != 'nt':
            env.setdefault('LANG', 'C.UTF-8')
        bayraklar = ['--stdout', '--stderr', '--batch', '--mode=realtime' if gercek_zaman else '--mode=fast']
        if goruntu:
            env['LABIRENT_EKRAN'] = str(gecici / 'ekran')
        else:
            bayraklar += ['--minimize', '--no-rendering']
        komut = [str(webots)] + bayraklar + [str(dunya)]
        if os.name != 'nt' and not os.environ.get('DISPLAY') and shutil.which('xvfb-run'):
            komut = ['xvfb-run', '-a', '-s', '-screen 0 1600x1000x24'] + komut
        t0 = time.monotonic()
        with open(gecici / 'webots.log', 'w', encoding='utf-8', errors='replace') as kayit:
            try:
                subprocess.run(komut, stdout=kayit, stderr=subprocess.STDOUT, env=env,
                               cwd=gecici, timeout=zaman_asimi)
                cikis_kodu = None
            except subprocess.TimeoutExpired:
                cikis_kodu = 'zaman aşımı (duvar saati)'
        satir = {'seed': seed, 'mod': mod, 'en_kisa': lab.en_kisa_yol(),
                 'duvar_saati_sn': round(time.monotonic() - t0, 1)}
        if sonuc_yolu.exists():
            s = json.loads(sonuc_yolu.read_text(encoding='utf-8'))
            satir.update({k: s.get(k) for k in ('basari', 'neden', 'model', 'ucus_sn', 'sure_sn', 'dusunme_sn',
                                                 'hamle', 'ziyaret', 'hamleler')})
            satir.update(s.get('karar', {}))
            if ham:
                Path(ham).mkdir(parents=True, exist_ok=True)
                shutil.copy(sonuc_yolu, Path(ham) / f's{seed}_{mod}.json')
        else:
            satir.update({'basari': False, 'neden': cikis_kodu or 'sonuç dosyası yok'})
        if goruntu and (gecici / 'ekran').is_dir():
            hedef = Path(goruntu) / f's{seed}_{mod}'
            shutil.copytree(gecici / 'ekran', hedef, dirs_exist_ok=True)
        return satir
    finally:
        if sakla:
            print(f'  saklandı: {gecici}')
        else:
            shutil.rmtree(gecici, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Görüntüsüz toplu labirent koşusu')
    ap.add_argument('--seedler', default='1-10')
    ap.add_argument('--modlar', default='klasik,sahte')
    ap.add_argument('--n', type=int, default=5)
    ap.add_argument('--dongu', type=int, default=2)
    ap.add_argument('--paralel', type=int, default=2)
    ap.add_argument('--zaman-asimi', type=float, default=600, help='koşu başına duvar saati sınırı (sn)')
    ap.add_argument('--cikti', type=Path, default=PROJE / 'sonuclar' / 'toplu.csv')
    ap.add_argument('--ham', type=Path, help='her koşunun sonuç JSON dosyasının kopyalanacağı klasör')
    ap.add_argument('--goruntu', type=Path, help='ekran görüntülerinin kopyalanacağı klasör')
    ap.add_argument('--gercek-zaman', action='store_true', help='Webots gerçek zaman modunda koşar')
    ap.add_argument('--sakla', action='store_true', help='geçici proje klasörlerini silme')
    ap.add_argument('--webots')
    a = ap.parse_args(argv)
    webots = webots_bul(a.webots)
    isler = [(s, m) for s in seed_listesi(a.seedler) for m in a.modlar.split(',')]
    print(f'{len(isler)} koşu, paralel {a.paralel}, Webots: {webots}')

    def is_kos(is_):
        satir = kos(webots, is_[0], is_[1], a.n, a.dongu, a.zaman_asimi, a.goruntu, a.gercek_zaman, a.sakla,
                    a.ham)
        print(f"  seed {satir['seed']:>3} {satir['mod']:<7} {'ÇIKTI' if satir['basari'] else 'BAŞARISIZ'}"
              f"  uçuş {satir.get('ucus_sn')} sn, hamle {satir.get('hamle')} (en kısa {satir['en_kisa']}),"
              f" LLM {satir.get('llm')}, yedek {satir.get('yedek')}, güvenlik {satir.get('guvenlik')},"
              f" {satir.get('neden')}", flush=True)
        return satir

    with ThreadPoolExecutor(max_workers=a.paralel) as havuz:
        satirlar = list(havuz.map(is_kos, isler))
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    with open(a.cikti, 'w', newline='', encoding='utf-8') as f:
        yazici = csv.DictWriter(f, fieldnames=ALANLAR, extrasaction='ignore')
        yazici.writeheader()
        yazici.writerows(satirlar)
    for mod in a.modlar.split(','):
        grup = [s for s in satirlar if s['mod'] == mod]
        basarili = [s for s in grup if s['basari']]
        ort = (sum(s['ucus_sn'] for s in basarili) / len(basarili)) if basarili else 0
        hamle = (sum(s['hamle'] for s in basarili) / len(basarili)) if basarili else 0
        sayi = {k: sum(s.get(k) or 0 for s in grup) for k in ('llm', 'yedek', 'guvenlik')}
        print(f"{mod}: {len(basarili)}/{len(grup)} çıktı, ortalama uçuş {ort:.1f} sn, ortalama hamle {hamle:.1f},"
              f" LLM {sayi['llm']} karar, yedek {sayi['yedek']}, güvenlik {sayi['guvenlik']}")
    print(f'CSV: {a.cikti}')
    return 0 if all(s['basari'] for s in satirlar) else 1


if __name__ == '__main__':
    sys.exit(main())
