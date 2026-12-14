import sys
import unittest
from collections import deque
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'controllers' / 'labirent_drone'))

import labirent as L  # noqa: E402


def komsu(hucre, yon):
    return (hucre[0] + L.ADIM[yon][0], hucre[1] + L.ADIM[yon][1])


def ic_gecitler(lab):
    gecitler = set()
    for i in range(lab.n):
        for j in range(lab.n):
            for yon in L.YONLER:
                nb = komsu((i, j), yon)
                if L.icinde_mi(nb, lab.n) and lab.acik_mi((i, j), yon):
                    gecitler.add(frozenset([(i, j), nb]))
    return gecitler


def mesafeler(lab):
    dist = {lab.baslangic: 0}
    q = deque([lab.baslangic])
    while q:
        c = q.popleft()
        for yon in L.YONLER:
            nb = komsu(c, yon)
            if L.icinde_mi(nb, lab.n) and lab.acik_mi(c, yon) and nb not in dist:
                dist[nb] = dist[c] + 1
                q.append(nb)
    return dist


def kenar_hucreleri(n):
    return [(i, j) for i in range(n) for j in range(n) if i in (0, n - 1) or j in (0, n - 1)]


class TestLabirent(unittest.TestCase):
    def test_ayni_seed_ayni_labirent(self):
        a, b = L.Labirent(5, 7), L.Labirent(5, 7)
        self.assertEqual(ic_gecitler(a), ic_gecitler(b))
        self.assertEqual(a.cikis, b.cikis)
        farkli = [L.Labirent(5, s) for s in range(8, 12)]
        self.assertTrue(any(ic_gecitler(f) != ic_gecitler(a) for f in farkli))

    def test_baslangic_orta_hucre(self):
        self.assertEqual(L.Labirent(5, 1).baslangic, (2, 2))
        self.assertEqual(L.Labirent(6, 1).baslangic, (3, 3))

    def test_acik_kenarlar_simetrik(self):
        for seed in range(20):
            lab = L.Labirent(5, seed)
            for i in range(5):
                for j in range(5):
                    for yon in L.YONLER:
                        nb = komsu((i, j), yon)
                        if L.icinde_mi(nb, 5):
                            self.assertEqual(lab.acik_mi((i, j), yon), lab.acik_mi(nb, L.TERS[yon]))

    def test_her_hucre_baslangictan_erisilebilir(self):
        for seed in range(30):
            for n in (4, 5, 7):
                self.assertEqual(len(mesafeler(L.Labirent(n, seed))), n * n)

    def test_dis_kenarda_yalniz_cikis_acik(self):
        for seed in range(30):
            lab = L.Labirent(5, seed)
            acik_dis = [(c, yon) for c in kenar_hucreleri(5) for yon in L.YONLER
                        if not L.icinde_mi(komsu(c, yon), 5) and lab.acik_mi(c, yon)]
            self.assertEqual(acik_dis, [lab.cikis])

    def test_dongu_sayisi_kadar_fazla_gecit(self):
        for seed in range(20):
            self.assertEqual(len(ic_gecitler(L.Labirent(5, seed, dongu=0))), 24)
            self.assertEqual(len(ic_gecitler(L.Labirent(5, seed, dongu=2))), 26)

    def test_cikis_baslangica_en_uzak_kenar_hucrelerinden(self):
        for seed in range(30):
            lab = L.Labirent(5, seed)
            dist = mesafeler(lab)
            en_uzak = max(dist[c] for c in kenar_hucreleri(5))
            self.assertEqual(dist[lab.cikis[0]], en_uzak)

    def test_en_kisa_yol_disari_cikis_dahil(self):
        for seed in range(10):
            lab = L.Labirent(5, seed)
            self.assertEqual(lab.en_kisa_yol(), mesafeler(lab)[lab.cikis[0]] + 1)

    def test_kapali_kenarlar_her_duvar_bir_kez(self):
        for seed in range(10):
            lab = L.Labirent(5, seed)
            duvarlar = lab.kapali_kenarlar()
            normal = set()
            for c, yon in duvarlar:
                self.assertFalse(lab.acik_mi(c, yon))
                nb = komsu(c, yon)
                anahtar = frozenset([c, nb]) if L.icinde_mi(nb, 5) else (c, yon)
                self.assertNotIn(anahtar, normal)
                normal.add(anahtar)
            ic_toplam = 2 * 5 * 4
            self.assertEqual(len(duvarlar), (ic_toplam - len(ic_gecitler(lab))) + (4 * 5 - 1))

    def test_geometri(self):
        self.assertEqual(L.hucre_merkezi((0, 0), 5, 0.6), (-1.2, -1.2))
        self.assertEqual(L.hucre_merkezi((2, 2), 5, 0.6), (0.0, 0.0))
        x, y = L.hucre_merkezi((4, 1), 5, 0.6)
        self.assertAlmostEqual(x, 1.2)
        self.assertAlmostEqual(y, -0.6)
        for i in range(5):
            for j in range(5):
                x, y = L.hucre_merkezi((i, j), 5, 0.6)
                self.assertEqual(L.hucre_bul(x + 0.2, y - 0.2, 5, 0.6), (i, j))

    def test_gecersiz_boyut(self):
        with self.assertRaises(ValueError):
            L.Labirent(1, 0)


if __name__ == '__main__':
    unittest.main()
