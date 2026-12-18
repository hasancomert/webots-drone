"""Laptopta LLM hız testi: hangi Ollama modeli hücre kararını süre sınırında verir?

Kullanım (labirent_drone klasöründen, Ollama açıkken):
    python tools/llm_hiz_testi.py qwen2.5:3b qwen2.5:7b [--tekrar 5] [--sinir 10] [--gerekce] [--url http://127.0.0.1:11434]

Her model önce ısıtılır (belleğe yüklenir). Sonra demo labirentinden alınmış
gerçek hücre durumları (llm modundaki gibi bütün açık yönlerle) controller'ın
gönderdiği mesajın aynısıyla sorulur.
Süre (medyan, en kötü), geçerli cevap oranı ve örnek kararlar yazılır (--gerekce ile gerekçeleriyle).
Hepsi geçerli olan ve en kötü süresi sınırın altında kalan en hızlı model önerilir.
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))

from algi import durum_olustur  # noqa: E402
from karar import YON_TR, LLMHatasi, istemci_olustur, kullanici_mesaji, sistem_mesaji  # noqa: E402
from labirent import YONLER, Labirent, icinde_mi, komsu  # noqa: E402
from tremaux import Tremaux  # noqa: E402

BOY = 0.6
DUVAR_YARI = 0.02


def koridor(lab, hucre, yon, boy=BOY):
    """Hücre merkezinden o yönde mesafe sensörünün göreceği uzaklık (m, en çok 2)."""
    mesafe, c = boy / 2 - DUVAR_YARI, hucre
    while lab.acik_mi(c, yon) and mesafe < 2.0:
        c = komsu(c, yon)
        if not icinde_mi(c, lab.n):
            return 2.0
        mesafe += boy
    return round(min(mesafe, 2.0), 2)


def ornek_durumlar(seed=121, adet=5, n=5, dongu=2):
    """Labirentlerde Trémaux ile gezip birden fazla açık yönü olan hücrelerde LLM'e
    gidecek durumları toplar. Seçenekler llm modundaki gibi bütün açık yönlerdir."""
    durumlar = []
    while len(durumlar) < adet:
        lab = Labirent(n, seed, dongu)
        t = Tremaux(n, lab.baslangic)
        while not t.bitti and len(durumlar) < adet:
            acik = {y: lab.acik_mi(t.hucre, y) for y in YONLER}
            t.gozlem(acik)
            yonler = [y for y in YONLER if acik[y]]
            if len(yonler) > 1:
                okuma = {y: koridor(lab, t.hucre, y) for y in YONLER}
                durumlar.append(durum_olustur(t, yonler, okuma, n))
            t.ilerle(t.secenekler().izinli[0])
        seed += 1
    return durumlar


def olc(verici, durumlar, n=5, saat=time.monotonic):
    sistem = sistem_mesaji(n, getattr(verici, 'gerekce', False))
    sonuc = {'sureler': [], 'gecerli': 0, 'toplam': len(durumlar), 'hatalar': [], 'ornekler': []}
    for d in durumlar:
        izinli = [s['yon'] for s in d['secenekler']]
        t0 = saat()
        try:
            cevap = verici.karar_ver(sistem, kullanici_mesaji(d), izinli, d)
            sonuc['gecerli'] += 1
            sonuc['ornekler'].append((cevap.yon, cevap.gerekce))
        except LLMHatasi as e:
            sonuc['hatalar'].append(str(e))
        sonuc['sureler'].append(round(saat() - t0, 3))
    return sonuc


def oner(sonuclar, sinir=10.0):
    """Hepsi geçerli ve en kötü süresi sınırın altında olanlardan medyanı en düşük model."""
    uygun = [(statistics.median(s['sureler']), model) for model, s in sonuclar.items()
             if s and s['toplam'] and s['gecerli'] == s['toplam'] and max(s['sureler']) < sinir]
    return min(uygun)[1] if uygun else None


def main(argv=None):
    ap = argparse.ArgumentParser(description='Ollama modellerinin hücre kararı hızını ölçer.')
    ap.add_argument('modeller', nargs='+', help='ör. qwen2.5:3b llama3.2:3b')
    ap.add_argument('--tekrar', type=int, default=5, help='sorulacak hücre durumu sayısı')
    ap.add_argument('--sinir', type=float, default=10.0, help='controller süre sınırı (LABIRENT_SURE)')
    ap.add_argument('--gerekce', action='store_true', help='modelden kısa sebep de iste (LABIRENT_GEREKCE=1)')
    ap.add_argument('--url', default='http://127.0.0.1:11434')
    a = ap.parse_args(argv)
    durumlar = ornek_durumlar(adet=a.tekrar)
    sonuclar = {}
    for model in a.modeller:
        print(f'{model}: ısıtılıyor (ilk yükleme uzun sürebilir)…', flush=True)
        try:
            isinma = istemci_olustur(model, a.url, a.sinir).isit()
        except LLMHatasi as e:
            print(f'  ulaşılamadı ya da model yok: {e}\n  Ollama açık mı? Model yüklü mü? -> ollama pull {model}')
            sonuclar[model] = None
            continue
        s = olc(istemci_olustur(model, a.url, a.sinir, a.gerekce), durumlar)
        sonuclar[model] = s
        print(f"  ısınma {isinma:.1f} sn · medyan {statistics.median(s['sureler']):.2f} sn · "
              f"en kötü {max(s['sureler']):.2f} sn · geçerli {s['gecerli']}/{s['toplam']}")
        for yon, gerekce in s['ornekler'][:3]:
            print(f'    {YON_TR[yon]}' + (f': {gerekce}' if gerekce else ''))
        for hata in s['hatalar'][:3]:
            print(f'    hata: {hata}')
    secilen = oner(sonuclar, a.sinir)
    if secilen:
        print(f'\nÖneri: {secilen}   (demo: .\\demo.ps1 -Model {secilen})')
        return 0
    if all(s is None for s in sonuclar.values()):
        print(f"\nHiçbir model denenemedi: Ollama'ya ulaşılamadı ya da modeller yüklü değil ({a.url}). "
              'Ollama açık mı? Yüklü modeller: ollama list')
        return 1
    print(f'\nHiçbir model {a.sinir:g} sn sınırına güvenle sığmadı. Daha küçük bir model deneyin '
          'ya da sınırı artırın (demo.ps1 -Sure 20).')
    return 1


if __name__ == '__main__':
    sys.exit(main())
