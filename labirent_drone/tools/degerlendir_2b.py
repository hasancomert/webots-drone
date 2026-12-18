"""2B (fiziksiz) değerlendirme: karar yöntemlerini çok sayıda labirentte karşılaştırır.

Webots kullanılmaz. Drone'un sensörü labirentin gerçek duvarlarıdır (koridor
uzunluğu llm_hiz_testi.koridor ile hesaplanır). Uçuş yoktur, yalnız kararlar
ölçülür. Kararı Webots controller'ının kullandığı pilot.Pilot verir; LLM'e
controller'ın gönderdiği mesajın aynısı gider ve aynı süre sınırı uygulanır.

Kullanım (labirent_drone klasöründen):
    python tools/degerlendir_2b.py --seedler 1-100 --modlar klasik,sahte
    python tools/degerlendir_2b.py --seedler 1-30 --modlar klasik,llm-kisitli,llm \\
        --model qwen2.5:3b --sure 15 --cikti sonuclar/2b_qwen.csv --ham sonuclar/2b_qwen_kararlar.jsonl

CSV her koşu için bir satır, JSONL (--ham) her karar için bir satırdır: LLM'e
giden mesaj, modelin ham cevabı, süre ve Ollama'nın token sayaçları.
"""
import argparse
import csv
import json
import os
import statistics
import sys
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from karar import (ArkaPlanKarar, LLMHatasi, SahteLLM, istemci_olustur,  # noqa: E402
                   kullanici_mesaji, sistem_mesaji)
from labirent import YONLER, Labirent  # noqa: E402
from llm_hiz_testi import koridor  # noqa: E402
from pilot import MODLAR, Pilot  # noqa: E402
from toplu_kosu import seed_listesi  # noqa: E402

LLM_MODLARI = ('llm', 'llm-kisitli')
KAYNAKLAR = ('llm', 'yedek', 'guvenlik', 'tremaux', 'otomatik')
ALANLAR = ['seed', 'mod', 'model', 'basari', 'neden', 'hamle', 'en_kisa', 'ziyaret', *KAYNAKLAR,
           'llm_orani', 'cikis_sunuldu', 'cikis_secilmedi', 'dusunme_sn', 'medyan_karar_sn', 'hamleler']


def calistir(lab, mod, verici=None, sure=10.0, butce=None, hamle_siniri=None):
    """Labirenti bir yöntemle çözer. (özet satırı, karar kayıtları) döndürür."""
    pilot = Pilot(lab.n, lab.baslangic, mod, butce)
    sistem = sistem_mesaji(lab.n, getattr(verici, 'gerekce', False))
    sayac = dict.fromkeys(KAYNAKLAR, 0)
    kararlar, sureler = [], []
    cikis_sunuldu = cikis_secilmedi = 0
    neden = 'hamle sınırı'
    for no in range(hamle_siniri or 20 * lab.n * lab.n):
        hucre = pilot.hafiza.hucre
        try:
            adim = pilot.adim({y: lab.acik_mi(hucre, y) for y in YONLER})
        except RuntimeError as e:
            neden = str(e)
            break
        kayit = {'adim': no, 'hucre': list(hucre), 'secenekler': list(adim.yonler)}
        if adim.sor:
            durum = pilot.durum({y: koridor(lab, hucre, y) for y in YONLER})
            istem = kullanici_mesaji(durum)
            arka = ArkaPlanKarar(verici, sistem, istem, adim.yonler, durum, sure)
            arka.bekle()
            kaynak, cevap, sebep = arka.sonuc()
            if kaynak == 'llm':
                yon, gerekce = cevap.yon, cevap.gerekce
                sureler.append(cevap.sure)
                kayit.update(sure=round(cevap.sure, 3), ham=cevap.ham, sayac=cevap.sayac or {})
                cikislar = [s['yon'] for s in durum['secenekler'] if s['cikis']]
                if cikislar:
                    cikis_sunuldu += 1
                    cikis_secilmedi += yon not in cikislar
            else:
                yon, aciklama = pilot.yedek()
                gerekce = f'{sebep} -> {aciklama}'
                kayit['sure'] = round(arka.gecen(), 3)
            kayit['istem'] = istem
        else:
            kaynak, yon, gerekce = adim.kaynak, adim.yonler[0], adim.aciklama
        kayit.update(kaynak=kaynak, yon=yon, gerekce=gerekce)
        sayac[kaynak] += 1
        kararlar.append(kayit)
        pilot.ilerle(yon)
        if pilot.hafiza.bitti:
            neden = 'çıkış bulundu'
            break
    h = pilot.hafiza
    satir = {'seed': lab.seed, 'mod': mod, 'model': '', 'basari': h.bitti, 'neden': neden,
             'hamle': len(h.hamleler), 'en_kisa': lab.en_kisa_yol(), 'ziyaret': len(h.ziyaret), **sayac,
             'llm_orani': round(sayac['llm'] / len(h.hamleler), 3) if h.hamleler else 0.0,
             'cikis_sunuldu': cikis_sunuldu, 'cikis_secilmedi': cikis_secilmedi,
             'dusunme_sn': round(sum(sureler), 2),
             'medyan_karar_sn': round(statistics.median(sureler), 3) if sureler else '',
             'hamleler': ''.join(h.hamleler)}
    return satir, kararlar


def ozet(satirlar, modlar):
    for mod in modlar:
        grup = [s for s in satirlar if s['mod'] == mod]
        if not grup:
            continue
        basarili = [s for s in grup if s['basari']]
        metin = f'{mod}: {len(basarili)}/{len(grup)} çıktı'
        if basarili:
            hamle = statistics.mean(s['hamle'] for s in basarili)
            kat = statistics.mean(s['hamle'] / s['en_kisa'] for s in basarili)
            metin += f' · ortalama hamle {hamle:.1f} (en kısa yolun {kat:.2f} katı)'
        toplam_hamle = sum(s['hamle'] for s in grup)
        if mod not in ('klasik',) and toplam_hamle:
            llm = sum(s['llm'] for s in grup)
            metin += (f" · LLM kararı %{100 * llm / toplam_hamle:.0f} ({llm} karar)"
                      f" · yedek {sum(s['yedek'] for s in grup)} · güvenlik {sum(s['guvenlik'] for s in grup)}")
            sunuldu = sum(s['cikis_sunuldu'] for s in grup)
            if sunuldu:
                metin += f" · çıkış görüldüğü halde seçilmedi {sum(s['cikis_secilmedi'] for s in grup)}/{sunuldu}"
            sureler = [s['medyan_karar_sn'] for s in grup if s['medyan_karar_sn'] != '']
            if sureler and mod in LLM_MODLARI:
                metin += f' · medyan karar {statistics.median(sureler):.2f} sn'
        print(metin)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Karar yöntemlerinin fiziksiz (2B) karşılaştırması')
    ap.add_argument('--seedler', default='1-30')
    ap.add_argument('--modlar', default='klasik,sahte')
    ap.add_argument('--n', type=int, default=5)
    ap.add_argument('--dongu', type=int, default=2)
    ap.add_argument('--model', default='qwen2.5:3b')
    ap.add_argument('--url', default='http://127.0.0.1:11434')
    ap.add_argument('--sure', type=float, default=10.0, help="karar başına süre sınırı (sn), controller'daki LABIRENT_SURE")
    ap.add_argument('--butce', type=int, help='hamle bütçesi (varsayılan 2·n²)')
    ap.add_argument('--cikti', type=Path, default=PROJE / 'sonuclar' / '2b.csv')
    ap.add_argument('--ham', type=Path, help='karar kayıtlarının yazılacağı JSONL dosyası')
    ap.add_argument('--gerekce', action='store_true', help='modelden yönün yanında kısa sebep de iste')
    a = ap.parse_args(argv)
    modlar = a.modlar.split(',')
    for mod in modlar:
        if mod not in MODLAR:
            ap.error(f'mod {MODLAR} içinden olmalı: {mod!r}')
    istemci = None
    if any(m in LLM_MODLARI for m in modlar):
        istemci = istemci_olustur(a.model, a.url, a.sure, a.gerekce)
        try:
            print(f'{a.model}: ısıtılıyor…', flush=True)
            istemci.isit()
        except LLMHatasi as e:
            print(f"Ollama'ya ulaşılamadı ya da model yok ({a.url}): {e}")
            return 1

    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    if a.ham:
        a.ham.parent.mkdir(parents=True, exist_ok=True)
    satirlar = []
    # Uzun LLM koşusu yarıda kalırsa biten koşular kaybolmasın diye her satır hemen yazılır.
    with open(a.cikti, 'w', newline='', encoding='utf-8') as f, \
            open(a.ham or os.devnull, 'w', encoding='utf-8') as ham:
        yazici = csv.DictWriter(f, fieldnames=ALANLAR)
        yazici.writeheader()
        for seed in seed_listesi(a.seedler):
            lab = Labirent(a.n, seed, a.dongu)
            for mod in modlar:
                verici = (SahteLLM(gecikme=0, seed=seed) if mod == 'sahte'
                          else istemci if mod in LLM_MODLARI else None)
                satir, kararlar = calistir(lab, mod, verici, a.sure, a.butce)
                satir['model'] = a.model if mod in LLM_MODLARI else ''
                satirlar.append(satir)
                yazici.writerow(satir)
                f.flush()
                for k in kararlar:
                    ham.write(json.dumps({'seed': seed, 'mod': mod, 'model': satir['model'], **k},
                                         ensure_ascii=False) + '\n')
                ham.flush()
                print(f"  seed {seed:>3} {mod:<11} {'ÇIKTI' if satir['basari'] else 'BAŞARISIZ'}"
                      f"  hamle {satir['hamle']} (en kısa {satir['en_kisa']}), LLM {satir['llm']},"
                      f" yedek {satir['yedek']}, güvenlik {satir['guvenlik']}", flush=True)
    ozet(satirlar, modlar)
    print(f'CSV: {a.cikti}' + (f' · kararlar: {a.ham}' if a.ham else ''))
    return 0 if all(s['basari'] for s in satirlar) else 1


if __name__ == '__main__':
    sys.exit(main())
