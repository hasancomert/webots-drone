"""Algı: mesafe sensörlerinden hücrenin açık tarafları ve LLM'e giden durum.

Drone hep doğuya baktığı için sensörler pusula yönlerine sabit karşılık gelir
(Webots'ta ölçüldü): front=doğu, left=kuzey, back=batı, right=güney.
"""
from guvenlik import yon_bilgisi
from labirent import YONLER, hucre_merkezi, icinde_mi, komsu

SENSOR_YON = {'front': 'D', 'left': 'K', 'back': 'B', 'right': 'G'}


def sensorden_yone(ham_mm):
    """{'front': mm, ...} -> {'D': metre, ...}"""
    return {SENSOR_YON[ad]: deger / 1000.0 for ad, deger in ham_mm.items()}


def acik_yonler(okuma_m, konum, hucre, n, boy):
    """Bir taraf, sensör hücre kenarının yarım hücre ötesini görüyorsa açıktır.

    Eşik drone'un o anki konumuna göre hesaplanır: merkezden kaymış drone yine
    doğru sonuç verir (merkezde: duvar 0,28 m, açık taraf en az 0,88 m, eşik 0,6 m).
    """
    cx, cy = hucre_merkezi(hucre, n, boy)
    kenar = {
        'D': cx + boy / 2 - konum[0],
        'B': konum[0] - (cx - boy / 2),
        'K': cy + boy / 2 - konum[1],
        'G': konum[1] - (cy - boy / 2),
    }
    return {y: okuma_m[y] > kenar[y] + boy / 2 for y in YONLER}


def dis_duvara(hucre, yon, n):
    """O yönde dış duvara kadar kaç hücre var."""
    i, j = hucre
    return {'D': n - 1 - i, 'B': i, 'K': n - 1 - j, 'G': j}[yon]


def durum_olustur(tremaux, izinli, okuma_m, n):
    """karar.kullanici_mesaji için durum sözlüğü."""
    hucre = tremaux.hucre
    harita = {y: yon_bilgisi(tremaux.acik, hucre, y, n) for y in izinli}
    return {
        'n': n,
        'hucre': hucre,
        'ziyaret_sayisi': len(tremaux.ziyaret),
        'secenekler': [{'yon': y,
                        'komsu_ziyaret': tremaux.ziyaret.get(komsu(hucre, y), 0),
                        'koridor_m': okuma_m[y],
                        'dis_duvar': dis_duvara(hucre, y, n),
                        'cikis': not icinde_mi(komsu(hucre, y), n),
                        'gecis': tremaux.gecis_sayisi(hucre, y),
                        'geldigi': y == tremaux.gelinen,
                        'kesif': harita[y]['kesif'],
                        'bilinen_cikis': harita[y]['cikis']} for y in izinli],
        'son_hamleler': tremaux.hamleler[-4:],
    }
