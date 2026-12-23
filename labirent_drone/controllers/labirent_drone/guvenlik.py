"""Güvenlik katmanı: LLM'in cevabı kullanılamazsa ya da hamle bütçesi dolarsa yönü seçer.

Drone'un gezdiği hücrelerde ölçtüğü açık taraflar bir harita oluşturur. Kapı, bilinen
bir hücrenin labirentin dışına (çıkış) ya da hiç gidilmemiş bir hücreye açılan
tarafıdır. Bilinen bir çıkış kapısı varsa ona, yoksa en yakın keşfedilmemiş kapıya,
bilinen geçitler üzerinden en kısa yoldan (BFS) gidilir. Her keşfedilmemiş kapı yeni
bir hücre açtığı için, çıkışa giden bir yol varsa bu kural sonunda çıkışı bulur.

Tamamen gezilmiş kollar (gereksiz_mi) modele sunulmaz: o kolda bütün hücreler gezildi ve
hiçbirinde çıkış yoktu, yani çıkış orada olamaz. Duvar gibi elenir.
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


def yon_rotasi(acik, hucre, yon, n):
    """Model bilinen bir yönü seçince sormadan gidilecek yol: hamle listesi, ilki hep `yon`.

    Bulunulan hücreye geri dönmeden, bilinen geçitler üzerinden en yakın keşif noktasına gider:
    keşfedilmemiş bir hücreye ya da dışarıya açılan bilinen hücre. Orada yeni bir şey görülür ya da
    model yeniden seçer. Komşu gezilmemişse, dışarıdaysa ya da o yolda gidilecek yer yoksa
    yalnız [yon] döner. Bilinen hücrelerden geçerken yeni bilgi olmadığı için yolda sorulmaz.
    """
    ilk = komsu(hucre, yon)
    if not icinde_mi(ilk, n) or ilk not in acik:
        return [yon]
    onceki = {ilk: None}  # hücre -> (önceki hücre, oradan gelinen yön)
    kuyruk = deque([ilk])
    while kuyruk:
        c = kuyruk.popleft()
        kapi = any(acik[c].get(y) and (not icinde_mi(komsu(c, y), n) or komsu(c, y) not in acik)
                   for y in YONLER)
        if kapi:
            yol = []
            while onceki[c] is not None:
                c, y = onceki[c]
                yol.append(y)
            return [yon] + yol[::-1]
        for y in YONLER:
            nb = komsu(c, y)
            if acik[c].get(y) and nb != hucre and nb not in onceki:
                onceki[nb] = (c, y)
                kuyruk.append(nb)
    return [yon]


def yon_bilgisi(acik, hucre, yon, n):
    """Bulunulan hücreden `yon`a çıkınca, bu hücreye geri dönmeden, bilinen geçitler üzerinden:
    keşfedilmemiş bir hücreye ve bilinen bir çıkışa en az kaç hamle var (yoksa None).

    İsteme giden bilgidir. 'kesif' ve 'cikis' ikisi de None ise o kol tamamen gezilmiştir:
    oraya gidip bir şey bulmadan geri dönülür (gereksiz_mi).
    """
    sonuc = {'kesif': None, 'cikis': None}
    ilk = komsu(hucre, yon)
    if not icinde_mi(ilk, n):
        sonuc['cikis'] = 1
        return sonuc
    if ilk not in acik:
        sonuc['kesif'] = 1
        return sonuc
    uzaklik = {ilk: 1}
    kuyruk = deque([ilk])
    while kuyruk:
        c = kuyruk.popleft()
        for y in YONLER:
            if not acik[c].get(y):
                continue
            nb = komsu(c, y)
            d = uzaklik[c] + 1
            if not icinde_mi(nb, n):
                sonuc['cikis'] = sonuc['cikis'] or d
            elif nb not in acik:
                sonuc['kesif'] = sonuc['kesif'] or d
            elif nb != hucre and nb not in uzaklik:
                uzaklik[nb] = d
                kuyruk.append(nb)
    return sonuc


def gereksiz_mi(acik, hucre, yon, n):
    """`yon` tamamen gezilmiş bir kola mı açılıyor (istemdeki GEREKSİZ etiketi)?

    O yoldan, bu hücreye dönmeden, ne keşfedilmemiş bir yere ne de bilinen bir çıkışa varılır:
    oradaki bütün hücreler gezildi ve ölçülen hiçbir tarafı dışarı açılmıyordu. Çıkış o tarafta
    olamaz (ölçümler doğruysa).
    """
    b = yon_bilgisi(acik, hucre, yon, n)
    return b['kesif'] is None and b['cikis'] is None


def yararli_yonler(acik, hucre, yonler, n):
    """yonler içinden tamamen gezilmiş kola açılmayanlar, sırası korunarak. Hepsi tamamen
    gezilmişse (tutarlı bir haritada olmaz) yonler olduğu gibi döner."""
    kalan = [y for y in yonler if not gereksiz_mi(acik, hucre, y, n)]
    return kalan or list(yonler)
