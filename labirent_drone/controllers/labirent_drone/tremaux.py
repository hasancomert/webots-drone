"""Trémaux algoritması: haritasız labirentte çıkışı garanti eden işaretleme kuralları.

İşaretler geçitlerin uçlarına (girişlere) konur. Bir girişten her geçişte o giriş
bir kez işaretlenir. Kurallar Wikipedia'daki sırayla uygulanır ("Maze-solving
algorithm", Trémaux bölümü):

1. Yalnız az önce geçilen giriş işaretliyse (ya da hiçbiri işaretli değilse)
   işaretsiz girişlerden herhangi biri seçilir.
2. Başka girişler işaretliyse, az önce geçilen giriş iki kez işaretli değilse
   geri dönülür (döngü kapanmıştır).
3. Yoksa en az işaretli girişlerden herhangi biri seçilir.

"Herhangi biri" denen yerde birden fazla seçenek varsa karar dışarıdan (LLM)
verilebilir; hangisi seçilirse seçilsin çıkış bulunur. Bulunulan hücrede dış
duvara açılan bir taraf varsa doğrudan çıkılır.
"""
from dataclasses import dataclass

from labirent import TERS, YONLER, icinde_mi, komsu


@dataclass
class Secenekler:
    tur: str      # 'cikis' | 'zorunlu' | 'secim'
    izinli: list  # izin verilen yönler (YONLER sırasıyla)
    kural: str    # ekranda gösterilecek açıklama


class Tremaux:
    def __init__(self, n, baslangic):
        self.n = n
        self.hucre = baslangic
        self.gelinen = None  # az önce geçilen giriş (bulunulan hücreden bakışla)
        self.isaret = {}     # (hücre, yön) -> işaret sayısı
        self.gecis = {}      # geçit -> kaç kez geçildi
        self.ziyaret = {baslangic: 1}
        self.acik = {}       # hücre -> {yön: açık mı}
        self.hamleler = []
        self.bitti = False
        self._son = None

    def gozlem(self, acik):
        self.acik[self.hucre] = dict(acik)

    def _isaret(self, hucre, yon):
        return self.isaret.get((hucre, yon), 0)

    def _gecit(self, hucre, yon):
        nb = komsu(hucre, yon)
        return frozenset([hucre, nb]) if icinde_mi(nb, self.n) else (hucre, yon)

    def gecis_sayisi(self, hucre, yon):
        return self.gecis.get(self._gecit(hucre, yon), 0)

    def _sonuc(self, tur, izinli, kural):
        self._son = Secenekler(tur, izinli, kural)
        return self._son

    def secenekler(self):
        if self.bitti:
            raise RuntimeError('drone zaten çıktı')
        if self.hucre not in self.acik:
            raise RuntimeError('önce gozlem() çağrılmalı')
        girisler = [y for y in YONLER if self.acik[self.hucre].get(y)]
        if not girisler:
            raise RuntimeError('hücrenin hiç açık tarafı yok')
        cikislar = [y for y in girisler if not icinde_mi(komsu(self.hucre, y), self.n)]
        if cikislar:
            return self._sonuc('cikis', cikislar[:1], 'Çıkış görünüyor')
        isaret = {y: self._isaret(self.hucre, y) for y in girisler}
        baska_isaretli = any(isaret[y] > 0 for y in girisler if y != self.gelinen)
        if not baska_isaretli:
            isaretsiz = [y for y in girisler if isaret[y] == 0]
            if isaretsiz:
                tur = 'secim' if len(isaretsiz) > 1 else 'zorunlu'
                kural = 'Kavşak: keşfedilmemiş yollar' if tur == 'secim' else 'Tek yol'
                return self._sonuc(tur, isaretsiz, kural)
        if baska_isaretli and self.gelinen is not None and isaret[self.gelinen] < 2:
            return self._sonuc('zorunlu', [self.gelinen], 'Döngü kapandı: geldiği yoldan geri dön')
        en_az = min(isaret.values())
        if en_az >= 2:
            raise RuntimeError('bütün girişler iki kez geçildi: çıkışa yol yok')
        izinli = [y for y in girisler if isaret[y] == en_az]
        if len(girisler) == 1:
            return self._sonuc('zorunlu', izinli, 'Çıkmaz: geri dön')
        tur = 'secim' if len(izinli) > 1 else 'zorunlu'
        return self._sonuc(tur, izinli, 'En az geçilen yol')

    def ilerle(self, yon, serbest=False):
        """Seçilen yöne bir hücre ilerler, işaretleri ve sayaçları günceller.

        serbest=True: yönü Trémaux değil LLM seçti. Yalnız o tarafın açık olması
        (duvar olmaması) aranır; Trémaux bu durumda yalnız hafıza tutar.
        """
        if serbest:
            if not self.acik.get(self.hucre, {}).get(yon):
                raise ValueError(f'{yon} yönünde duvar var')
        elif self._son is None or yon not in self._son.izinli:
            raise ValueError(f'{yon} yönü şu an izinli değil')
        eski = self.hucre
        self.isaret[(eski, yon)] = self._isaret(eski, yon) + 1
        gecit = self._gecit(eski, yon)
        self.gecis[gecit] = self.gecis.get(gecit, 0) + 1
        self.hamleler.append(yon)
        self._son = None
        yeni = komsu(eski, yon)
        self.hucre = yeni
        if not icinde_mi(yeni, self.n):
            self.bitti = True
            return
        self.isaret[(yeni, TERS[yon])] = self._isaret(yeni, TERS[yon]) + 1
        self.gelinen = TERS[yon]
        self.ziyaret[yeni] = self.ziyaret.get(yeni, 0) + 1
