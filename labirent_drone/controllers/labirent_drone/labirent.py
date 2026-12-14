"""Labirent üretimi ve ızgara geometrisi.

Hücreler (i, j) ile gösterilir: i doğuya (+x), j kuzeye (+y) doğru artar.
Labirent dünyanın (0, 0) noktasında ortalanır.

Bu modülü dünya üretici ve testler kullanır. Drone'un controller'ı iç
duvarları bilmez; yalnız geometri fonksiyonlarını kullanır.
"""
import random
from collections import deque

YONLER = ('K', 'D', 'G', 'B')  # Kuzey (+y), Doğu (+x), Güney (-y), Batı (-x)
ADIM = {'K': (0, 1), 'D': (1, 0), 'G': (0, -1), 'B': (-1, 0)}
TERS = {'K': 'G', 'D': 'B', 'G': 'K', 'B': 'D'}


def komsu(hucre, yon):
    return (hucre[0] + ADIM[yon][0], hucre[1] + ADIM[yon][1])


def icinde_mi(hucre, n):
    return 0 <= hucre[0] < n and 0 <= hucre[1] < n


def hucre_merkezi(hucre, n, boy):
    yarim = (n - 1) / 2
    return ((hucre[0] - yarim) * boy, (hucre[1] - yarim) * boy)


def hucre_bul(x, y, n, boy):
    yarim = (n - 1) / 2
    return (int(round(x / boy + yarim)), int(round(y / boy + yarim)))


class Labirent:
    """Seed'den üretilen N×N labirent: geri izlemeli DFS + `dongu` kadar fazladan geçit."""

    def __init__(self, n, seed, dongu=2):
        if n < 2:
            raise ValueError('labirent en az 2x2 olmalı')
        self.n = n
        self.seed = seed
        self.baslangic = (n // 2, n // 2)
        rng = random.Random(seed)
        self._gecitler = set()  # frozenset({hücre, komşu})
        self._agac_kur(rng)
        self._dongu_ekle(rng, dongu)
        self.cikis = self._cikis_sec(rng)

    def _agac_kur(self, rng):
        ziyaret = {self.baslangic}
        yigin = [self.baslangic]
        while yigin:
            c = yigin[-1]
            adaylar = [komsu(c, y) for y in YONLER
                       if icinde_mi(komsu(c, y), self.n) and komsu(c, y) not in ziyaret]
            if not adaylar:
                yigin.pop()
                continue
            nb = rng.choice(adaylar)
            self._gecitler.add(frozenset([c, nb]))
            ziyaret.add(nb)
            yigin.append(nb)

    def _dongu_ekle(self, rng, dongu):
        kapali = sorted({frozenset([(i, j), komsu((i, j), y)])
                         for i in range(self.n) for j in range(self.n) for y in ('K', 'D')
                         if icinde_mi(komsu((i, j), y), self.n)} - self._gecitler,
                        key=lambda g: sorted(g))
        for gecit in rng.sample(kapali, min(dongu, len(kapali))):
            self._gecitler.add(gecit)

    def _mesafeler(self):
        dist = {self.baslangic: 0}
        q = deque([self.baslangic])
        while q:
            c = q.popleft()
            for y in YONLER:
                nb = komsu(c, y)
                if frozenset([c, nb]) in self._gecitler and nb not in dist:
                    dist[nb] = dist[c] + 1
                    q.append(nb)
        return dist

    def _cikis_sec(self, rng):
        dist = self._mesafeler()
        kenar = [(i, j) for i in range(self.n) for j in range(self.n)
                 if i in (0, self.n - 1) or j in (0, self.n - 1)]
        en_uzak = max(dist[c] for c in kenar)
        hucre = rng.choice(sorted(c for c in kenar if dist[c] == en_uzak))
        disari = [y for y in YONLER if not icinde_mi(komsu(hucre, y), self.n)]
        return (hucre, rng.choice(disari))

    def acik_mi(self, hucre, yon):
        nb = komsu(hucre, yon)
        if not icinde_mi(nb, self.n):
            return (hucre, yon) == self.cikis
        return frozenset([hucre, nb]) in self._gecitler

    def en_kisa_yol(self):
        return self._mesafeler()[self.cikis[0]] + 1

    def kapali_kenarlar(self):
        """Her duvarı bir kez döndürür: iç duvarlar K/D tarafından, dış duvarlar kendi tarafından."""
        duvarlar = []
        for i in range(self.n):
            for j in range(self.n):
                c = (i, j)
                for y in YONLER:
                    nb = komsu(c, y)
                    ic = icinde_mi(nb, self.n)
                    if ic and y not in ('K', 'D'):
                        continue
                    if not self.acik_mi(c, y):
                        duvarlar.append((c, y))
        return duvarlar
