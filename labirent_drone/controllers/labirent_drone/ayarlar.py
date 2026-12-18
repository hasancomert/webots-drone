"""Controller ayarları: dünya dosyasındaki controllerArgs ve ortam değişkenleri.

Öncelik: ortam değişkeni > controllerArgs > varsayılan. Boş ortam değişkeni
yok sayılır. Dünya dosyası ölçüleri (--n, --boy, --irtifa) ve isterse mod ile
modeli verir; toplu koşu ve demo betiği ortam değişkenleriyle ezer.

    LABIRENT_MOD      llm | llm-kisitli | sahte | klasik (pilot.py'de açıklandı)
    LABIRENT_MODEL    Ollama model adı
    LABIRENT_OLLAMA   Ollama adresi (varsayılan http://127.0.0.1:11434)
    LABIRENT_SURE     LLM süre sınırı, saniye (varsayılan 10; aşılırsa karar yedeğe düşer)
    LABIRENT_SONUC    sonuç JSON dosyası
    LABIRENT_CIK      1 ise bitince Webots kapanır
    LABIRENT_EKRAN    ekran görüntüleri klasörü (görsel kontrol için)
    LABIRENT_ZAMAN    simülasyon süresi sınırı, saniye (varsayılan 240)
    LABIRENT_DURAKLAT 1 ise LLM düşünürken simülasyon durur (toplu koşu için)
    LABIRENT_GEREKCE  1 ise modelden yönün yanında kısa bir sebep de istenir (yavaşlatır)
    LABIRENT_CEKIRDEK Ollama'nın kullanacağı CPU iş parçacığı sayısı (boş: Ollama seçer).
                      GPU'suz makinede Webots bir çekirdeği meşgul ederken model hepsini
                      isterse karar çok yavaşlar; o zaman çekirdek sayısının bir eksiği verilir.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

MODLAR = ('llm', 'llm-kisitli', 'sahte', 'klasik')


@dataclass
class Ayarlar:
    n: int
    boy: float
    irtifa: float
    mod: str
    model: str
    ollama: str
    sure: float
    sonuc: Optional[Path]
    cik: bool
    ekran: Optional[Path]
    zaman_siniri: float
    duraklat: bool
    gerekce: bool
    cekirdek: Optional[int]


def _pozitif(ad, metin):
    try:
        deger = float(metin)
    except ValueError:
        raise ValueError(f'{ad} sayı olmalı: {metin!r}') from None
    if deger <= 0:
        raise ValueError(f'{ad} sıfırdan büyük olmalı: {metin!r}')
    return deger


def _tam_sayi(ad, metin):
    if not metin:
        return None
    if not metin.isdigit() or int(metin) < 1:
        raise ValueError(f'{ad} pozitif tam sayı olmalı: {metin!r}')
    return int(metin)


def _evet(metin):
    return metin.strip().lower() in ('1', 'true', 'evet')


def ayarlar(argv, env):
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument('--n', type=int, default=5)
    p.add_argument('--boy', type=float, default=0.6)
    p.add_argument('--irtifa', type=float, default=0.3)
    p.add_argument('--mod', default='llm')
    p.add_argument('--model', default='qwen2.5:3b')
    a, _ = p.parse_known_args(argv)

    def ortam(ad, varsayilan):
        return env.get(ad) or varsayilan

    mod = ortam('LABIRENT_MOD', a.mod)
    if mod not in MODLAR:
        raise ValueError(f'mod {MODLAR} içinden olmalı: {mod!r}')
    sonuc, ekran = env.get('LABIRENT_SONUC'), env.get('LABIRENT_EKRAN')
    return Ayarlar(
        n=a.n, boy=a.boy, irtifa=a.irtifa, mod=mod,
        model=ortam('LABIRENT_MODEL', a.model),
        ollama=ortam('LABIRENT_OLLAMA', 'http://127.0.0.1:11434'),
        sure=_pozitif('LABIRENT_SURE', ortam('LABIRENT_SURE', '10')),
        sonuc=Path(sonuc) if sonuc else None,
        cik=_evet(env.get('LABIRENT_CIK', '')),
        ekran=Path(ekran) if ekran else None,
        zaman_siniri=_pozitif('LABIRENT_ZAMAN', ortam('LABIRENT_ZAMAN', '240')),
        duraklat=_evet(env.get('LABIRENT_DURAKLAT', '')),
        gerekce=_evet(env.get('LABIRENT_GEREKCE', '')),
        cekirdek=_tam_sayi('LABIRENT_CEKIRDEK', env.get('LABIRENT_CEKIRDEK', '')),
    )
