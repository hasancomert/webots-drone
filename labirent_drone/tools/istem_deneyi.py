"""İstem biçimlerini kayıtlı labirent durumlarında karşılaştırır (Ollama açıkken).

degerlendir_2b.py'nin kararlar JSONL dosyasındaki hamleler tekrar oynatılır; seçenekleri farklı
etiketli (ör. YENİ ve GEREKSİZ birlikte) durumlar toplanır ve her biçimle modele bir kez sorulur.
--geri-donus ile yalnız geri dönülmesi gereken durumlar alınır: YENİ, ÇIKIŞ ve bilinen çıkış yok,
en az bir GEZİLDİ var. "Doğru tür" sayılan cevap: ÇIKIŞ varsa ÇIKIŞ; bilinen çıkışa giden yol varsa
onun en kısası; yoksa YENİ; o da yoksa en yakın GEZİLDİ.
Kayıtlar eski pilotla (yol_takibi=False) oynatılır: kayıttaki her hamle o zamanki kararlardır.

İstem metni karar.py'den alınır (yalnız kötü etiketin adı değişir). 2026-12-22'ye kadar araç metnin
kendi kopyasını kullanıyordu: o kopyada GEZİLDİ tanımında "ya da bilinen çıkış" yoktu ve bilinen
çıkışa giden yol "o yoldan None hamlede" diye yazılıyordu. sonuclar/istem_gelistirme/istem_deneyi.txt
o sürümle üretildi.

Kullanım (labirent_drone klasöründen):
    python tools/istem_deneyi.py sonuclar/2b_qwen2.5-3b_kararlar.jsonl --seedler 1,2 --durum 30 \\
        --bicimler yon,hedef --etiket GEREKSİZ
    python tools/istem_deneyi.py sonuclar/2b_qwen2.5-3b_etiketli_kararlar.jsonl --seedler 1-10 \\
        --durum 100 --bicimler hedef,hedef-s --geri-donus

Biçimler:
    yon     cevap yalnız {"yon"}
    hedef   önce gidilecek yerin etiketi, sonra yön: {"hedef", "yon"} (karar.py'deki biçim)
    hedef-s hedef, ama şemada yalnız o hücredeki etiketler (karar.py'de 2026-12-22'den beri)
"""
import argparse
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import karar  # noqa: E402
import labirent as L  # noqa: E402
from karar import YON_JSON  # noqa: E402
from pilot import Pilot  # noqa: E402
from toplu_kosu import seed_listesi  # noqa: E402

JSON_YON = {v: k for k, v in YON_JSON.items()}


def tur(s, kotu):
    if s['cikis']:
        return 'ÇIKIŞ'
    if s['komsu_ziyaret'] == 0:
        return 'YENİ'
    return kotu if s['kesif'] is None and s.get('bilinen_cikis') is None else 'GEZİLDİ'


def puan(s, kotu):
    """Küçük olan daha iyi: ÇIKIŞ, bilinen çıkışa giden yol (kısası önce), YENİ, en yakın GEZİLDİ, kötü etiket.

    Çıkış tek olduğu için bilinen çıkışa gitmek keşfetmekten iyidir.
    """
    t = tur(s, kotu)
    if t == 'ÇIKIŞ':
        return 0
    if s.get('bilinen_cikis') is not None:
        return 0.5 + s['bilinen_cikis'] / 1000
    if t == 'YENİ':
        return 1
    if t == 'GEZİLDİ':
        return 2 + s['kesif'] / 100
    return 9


def sistem(n, kotu, bicim):
    """karar.py'deki sistem mesajı; yalnız kötü etiketin adı ve 'yon' biçiminde cevap talimatı değişir."""
    metin = karar.sistem_mesaji(n).replace('GEREKSİZ', kotu)
    if bicim == 'yon':
        metin = metin[:metin.index('Cevabını yalnız JSON')] + \
            'Cevabını yalnız JSON olarak ver: {"yon": "..."} ("yon" seçeneklerden biri).'
    return metin


def kullanici(d, kotu):
    """karar.py'deki kullanıcı mesajı; yalnız kötü etiketin adı değişir."""
    return karar.kullanici_mesaji(d).replace('GEREKSİZ', kotu)


def sor(a, d, bicim):
    etiketler = ['ÇIKIŞ', 'YENİ', 'GEZİLDİ', a.etiket]
    ozellik = {}
    if bicim == 'hedef':
        ozellik['hedef'] = {'type': 'string', 'enum': etiketler}
    elif bicim == 'hedef-s':
        var = {tur(s, a.etiket) for s in d['secenekler']}
        ozellik['hedef'] = {'type': 'string', 'enum': [e for e in etiketler if e in var]}
    ozellik['yon'] = {'type': 'string', 'enum': [YON_JSON[s['yon']] for s in d['secenekler']]}
    govde = {'model': a.model, 'stream': False, 'options': {'temperature': 0, 'seed': 0},
             'messages': [{'role': 'system', 'content': sistem(d['n'], a.etiket, bicim)},
                          {'role': 'user', 'content': kullanici(d, a.etiket)}],
             'format': {'type': 'object', 'properties': ozellik, 'required': list(ozellik)}}
    istek = urllib.request.Request(a.url + '/api/chat', json.dumps(govde).encode('utf-8'),
                                   {'Content-Type': 'application/json'})
    acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with acici.open(istek, timeout=120) as r:
        cevap = json.loads(json.loads(r.read())['message']['content'])
    return JSON_YON[cevap['yon']], cevap.get('hedef')


def durumlar(kayit_yolu, seedler, n, dongu, etiket, mod='llm', geri_donus=False):
    kayit = [json.loads(s) for s in Path(kayit_yolu).read_text(encoding='utf-8').splitlines() if s.strip()]
    kayit = [r for r in kayit if r.get('mod', mod) == mod]
    bulunan = []
    for seed in seedler:
        lab = L.Labirent(n, seed, dongu)
        p = Pilot(n, lab.baslangic, 'llm', yol_takibi=False, gereksizi_ele=False)
        for r in [r for r in kayit if r['seed'] == seed]:
            adim = p.adim({y: lab.acik_mi(p.hafiza.hucre, y) for y in L.YONLER})
            if adim.sor:
                d = p.durum({y: 0.9 for y in L.YONLER})
                turler = {tur(s, etiket) for s in d['secenekler']}
                if geri_donus:
                    cikis_biliniyor = any(s.get('bilinen_cikis') is not None for s in d['secenekler'])
                    if 'GEZİLDİ' in turler and not turler & {'YENİ', 'ÇIKIŞ'} and not cikis_biliniyor:
                        bulunan.append(d)
                elif len(turler) > 1:
                    bulunan.append(d)
            p.ilerle(r['yon'])
            if p.hafiza.bitti:
                break
    return bulunan


def main(argv=None):
    ap = argparse.ArgumentParser(description='İstem biçimlerini kayıtlı durumlarda karşılaştırır.')
    ap.add_argument('kararlar', type=Path, help='degerlendir_2b.py --ham çıktısı (JSONL)')
    ap.add_argument('--seedler', default='1,2', help="'1,2' ya da '1-10'")
    ap.add_argument('--geri-donus', action='store_true',
                    help='yalnız YENİ, ÇIKIŞ ve bilinen çıkış olmayan, en az bir GEZİLDİ olan durumlar')
    ap.add_argument('--mod', default='llm', help='JSONL içinde hangi modun hamleleri oynatılsın')
    ap.add_argument('--n', type=int, default=5)
    ap.add_argument('--dongu', type=int, default=2)
    ap.add_argument('--durum', type=int, default=30, help='en çok kaç durum (rastgele, tohum 0)')
    ap.add_argument('--bicimler', default='yon,hedef')
    ap.add_argument('--etiket', default='GEREKSİZ',
                    help='keşfedilecek yeri kalmamış yönün etiketi; virgülle birden çok (ör. BOŞ,ÇIKMAZ,GEREKSİZ)')
    ap.add_argument('--model', default='qwen2.5:3b')
    ap.add_argument('--url', default='http://127.0.0.1:11434')
    a = ap.parse_args(argv)
    etiketler = a.etiket.split(',')
    for a.etiket in etiketler:
        _karsilastir(a)


def _karsilastir(a):
    # durum seçimi etiket adından bağımsız: türler aynı, yalnız kötü etiketin adı değişir
    ds = durumlar(a.kararlar, seed_listesi(a.seedler), a.n, a.dongu, a.etiket, a.mod, a.geri_donus)
    random.Random(0).shuffle(ds)
    ds = ds[:a.durum]
    print(f'{len(ds)} durum, model {a.model}, etiket {a.etiket}')
    for bicim in a.bicimler.split(','):
        dogru = ilk = kotu = 0
        t0 = time.time()
        for d in ds:
            y, _ = sor(a, d, bicim)
            secilen = next(s for s in d['secenekler'] if s['yon'] == y)
            dogru += puan(secilen, a.etiket) == min(puan(s, a.etiket) for s in d['secenekler'])
            kotu += tur(secilen, a.etiket) == a.etiket
            ilk += y == d['secenekler'][0]['yon']
        print(f'{bicim:8s} doğru tür {dogru}/{len(ds)} · {a.etiket} seçti {kotu} · '
              f'ilk seçenek {ilk} · {time.time() - t0:.0f} sn')


if __name__ == '__main__':
    main()
