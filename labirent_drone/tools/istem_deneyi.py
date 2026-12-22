"""İstem biçimlerini kayıtlı labirent durumlarında karşılaştırır (Ollama açıkken).

degerlendir_2b.py'nin kararlar JSONL dosyasındaki hamleler tekrar oynatılır; seçenekleri farklı
etiketli (ör. YENİ ve GEREKSİZ birlikte) durumlar toplanır ve her biçimle modele bir kez sorulur.
"Doğru tür" sayılan cevap: ÇIKIŞ varsa ÇIKIŞ, yoksa YENİ, o da yoksa en yakın GEZİLDİ.

Kullanım (labirent_drone klasöründen):
    python tools/istem_deneyi.py sonuclar/2b_qwen2.5-3b_kararlar.jsonl --seedler 1,2 --durum 30 \\
        --bicimler yon,hedef --etiket GEREKSİZ

Biçimler:
    yon     cevap yalnız {"yon"}
    hedef   önce gidilecek yerin etiketi, sonra yön: {"hedef", "yon"} (karar.py'deki biçim)
    hedef-s hedef, ama şemada yalnız o hücredeki etiketler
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

import labirent as L  # noqa: E402
from karar import YON_JSON  # noqa: E402
from pilot import Pilot  # noqa: E402

JSON_YON = {v: k for k, v in YON_JSON.items()}


def tur(s, kotu):
    if s['cikis']:
        return 'ÇIKIŞ'
    if s['komsu_ziyaret'] == 0:
        return 'YENİ'
    return kotu if s['kesif'] is None and s.get('bilinen_cikis') is None else 'GEZİLDİ'


def puan(s, kotu):
    t = tur(s, kotu)
    if t == 'GEZİLDİ':
        return 2 + (s['kesif'] or 0) / 100
    return {'ÇIKIŞ': 0, 'YENİ': 1}.get(t, 9)


def satir(s, kotu):
    t = tur(s, kotu)
    g = ' (geldiğin yön)' if s['geldigi'] else ''
    if t == 'ÇIKIŞ':
        return 'ÇIKIŞ: bu taraf labirentin dışına açılıyor'
    if t == 'YENİ':
        return 'YENİ: hiç gidilmemiş hücre'
    if t == kotu:
        return f"{kotu}{g}: {s['komsu_ziyaret']} kez gidildi, o tarafta keşfedilmemiş yer kalmadı"
    return (f"GEZİLDİ{g}: {s['komsu_ziyaret']} kez gidildi, o yoldan {s['kesif']} hamlede "
            "keşfedilmemiş bir yere varılır")


def sistem(n, kotu, bicim):
    metin = (f"Sen bir keşif drone'unun karar birimisin. {n}x{n} hücrelik bir labirentin içindesin ve dış "
             "duvardaki tek ÇIKIŞI arıyorsun. İç duvarların yerini bilmiyorsun; gezdiğin hücrelerden bir "
             "harita çıkarıyorsun. Her hücrede gidebileceğin yönler etiketli verilir (duvarlar listede "
             "yoktur); hangisine gideceğine sen karar verirsin. Amacın çıkışa olabildiğince az hamleyle "
             "ulaşmak.\n"
             "Etiketler: ÇIKIŞ = o taraf labirentin dışı. YENİ = hiç gidilmemiş hücre. GEZİLDİ = daha önce "
             f"gidildi ama o yolun ötesinde keşfedilmemiş yer var. {kotu} = o taraf tamamen gezildi, orada "
             "keşfedilecek yer kalmadı.\n"
             f"Çıkış yalnız keşfedilmemiş yerlerde olabilir; {kotu} bir yola girmek hamle kaybettirir.\n")
    if bicim == 'yon':
        return metin + 'Cevabını yalnız JSON olarak ver: {"yon": "..."} ("yon" seçeneklerden biri).'
    return metin + ('Cevabını yalnız JSON olarak ver: {"hedef": "...", "yon": "..."}. Önce "hedef"e gitmek '
                    f'istediğin yerin etiketini (ÇIKIŞ, YENİ, GEZİLDİ ya da {kotu}), sonra "yon"a o '
                    'etiketli seçeneğin yönünü yaz.')


def kullanici(d, kotu):
    sat = [f"Konum: hücre ({d['hucre'][0]},{d['hucre'][1]}), labirent {d['n']}x{d['n']}. "
           f"Ziyaret edilen hücre: {d['ziyaret_sayisi']}/{d['n'] ** 2}.", 'Seçenekler:']
    sat += [f"- {YON_JSON[s['yon']]}: {satir(s, kotu)}" for s in d['secenekler']]
    sat.append('Hangi yönü seçiyorsun?')
    return '\n'.join(sat)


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


def durumlar(kayit_yolu, seedler, n, dongu, etiket, mod='llm'):
    kayit = [json.loads(s) for s in Path(kayit_yolu).read_text(encoding='utf-8').splitlines() if s.strip()]
    kayit = [r for r in kayit if r.get('mod', mod) == mod]
    bulunan = []
    for seed in seedler:
        lab = L.Labirent(n, seed, dongu)
        p = Pilot(n, lab.baslangic, 'llm')
        for r in [r for r in kayit if r['seed'] == seed]:
            adim = p.adim({y: lab.acik_mi(p.hafiza.hucre, y) for y in L.YONLER})
            if adim.sor:
                d = p.durum({y: 0.9 for y in L.YONLER})
                if len({tur(s, etiket) for s in d['secenekler']}) > 1:
                    bulunan.append(d)
            p.ilerle(r['yon'])
            if p.hafiza.bitti:
                break
    return bulunan


def main(argv=None):
    ap = argparse.ArgumentParser(description='İstem biçimlerini kayıtlı durumlarda karşılaştırır.')
    ap.add_argument('kararlar', type=Path, help='degerlendir_2b.py --ham çıktısı (JSONL)')
    ap.add_argument('--seedler', default='1,2')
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
    ds = durumlar(a.kararlar, [int(s) for s in a.seedler.split(',')], a.n, a.dongu, a.etiket, a.mod)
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
