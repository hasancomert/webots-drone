"""Güvenlik katmanı: LLM'in cevabı kullanılamazsa ya da hamle bütçesi dolarsa yönü seçer.

Drone'un gezdiği hücrelerde ölçtüğü açık taraflar bir harita oluşturur. Kapı, bilinen
bir hücrenin labirentin dışına (çıkış) ya da hiç gidilmemiş bir hücreye açılan
tarafıdır. Bilinen bir çıkış kapısı varsa ona, yoksa en yakın keşfedilmemiş kapıya,
bilinen geçitler üzerinden en kısa yoldan (BFS) gidilir. Her keşfedilmemiş kapı yeni
bir hücre açtığı için, çıkışa giden bir yol varsa bu kural sonunda çıkışı bulur.
"""
from collections import deque

from labirent import YONLER, icinde_mi, komsu


def kesif_yonu(acik, hucre, n):
    """acik: {hücre: {yön: açık mı}} (gezilmiş hücreler). Gidilecek ilk yönü döndürür."""
    ilk = {hucre: None}  # hücre -> oraya giden yolun ilk adımı
    sira = [hucre]       # BFS sırası: yakın hücreler önce
    kuyruk = deque([hucre])
    while kuyruk:
        c = kuyruk.popleft()
        for y in YONLER:
            nb = komsu(c, y)
            if acik[c].get(y) and icinde_mi(nb, n) and nb in acik and nb not in ilk:
                ilk[nb] = ilk[c] or y
                sira.append(nb)
                kuyruk.append(nb)

    def kapilar(c, cikis):
        sonuc = []
        for y in YONLER:
            nb = komsu(c, y)
            if not acik[c].get(y):
                continue
            if (not icinde_mi(nb, n)) if cikis else (icinde_mi(nb, n) and nb not in acik):
                sonuc.append(y)
        return sonuc

    for cikis in (True, False):
        for c in sira:
            k = kapilar(c, cikis)
            if k:
                return ilk[c] or k[0]
    raise RuntimeError('keşfedilecek kapı kalmadı: çıkışa yol yok')
