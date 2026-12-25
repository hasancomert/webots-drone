// Sitenin labirenti: n×n ızgara, iç kenarlarda duvar, başlangıç ve bitiş hücresi. Dış duvar hep
// kapalıdır. Duvarı yalnız simülasyon bilir; drone'a gozlem() ile bulunduğu hücrenin tarafları verilir.
//
// Kenar anahtarı: (i,j) ile doğusundaki (i+1,j) arası "i,j,D"; (i,j) ile kuzeyindeki (i,j+1) arası "i,j,K".
// Tahta (ekran) koordinatı: hücre boyu 1, x doğuya, y aşağı (güneye) doğru artar; üst satır j = n-1.
import { YONLER, anahtar, icinde, komsu } from './cekirdek.js';

export const esit = (a, b) => a[0] === b[0] && a[1] === b[1];

export function kenarAnahtari(c, y, n) {
  const nb = komsu(c, y);
  if (!icinde(c, n) || !icinde(nb, n)) return null;
  if (y === 'D') return `${c[0]},${c[1]},D`;
  if (y === 'B') return `${nb[0]},${nb[1]},D`;
  if (y === 'K') return `${c[0]},${c[1]},K`;
  return `${nb[0]},${nb[1]},K`;
}

export function tumKenarlar(n) {
  const kenarlar = [];
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      if (i < n - 1) kenarlar.push(`${i},${j},D`);
      if (j < n - 1) kenarlar.push(`${i},${j},K`);
    }
  }
  return kenarlar;
}

export function bosLabirent(n = 6) {
  return { n, duvarlar: new Set(), baslangic: [0, 0], bitis: [n - 1, n - 1], tohum: null };
}

export function acikMi(lab, c, y) {
  const k = kenarAnahtari(c, y, lab.n);
  return k !== null && !lab.duvarlar.has(k);
}

// Duvarı koyar (var=true) ya da kaldırır. Yeni bir labirent döndürür; eskisi değişmez (geri alma için).
export function duvarAyarla(lab, kenar, var_) {
  const duvarlar = new Set(lab.duvarlar);
  if (var_) duvarlar.add(kenar);
  else duvarlar.delete(kenar);
  return { ...lab, duvarlar };
}

// Drone'un hücrede ölçtüğü: açık taraflar ve, aradaki taraf açıksa, yandaki bitiş hücresi.
export function gozlem(lab, c) {
  const acik = {};
  let bitis = null;
  for (const y of YONLER) {
    acik[y] = acikMi(lab, c, y);
    if (acik[y] && esit(komsu(c, y), lab.bitis)) bitis = komsu(c, y);
  }
  return { acik, bitis };
}

// Kaynaktan her hücreye en az kaç hamle (açık kenarlardan, BFS). Map("i,j" -> hamle)
export function mesafeler(lab, kaynak) {
  const d = new Map([[anahtar(kaynak), 0]]);
  const sira = [kaynak];
  for (let s = 0; s < sira.length; s++) {
    const c = sira[s];
    for (const y of YONLER) {
      const nb = komsu(c, y);
      if (acikMi(lab, c, y) && !d.has(anahtar(nb))) {
        d.set(anahtar(nb), d.get(anahtar(c)) + 1);
        sira.push(nb);
      }
    }
  }
  return d;
}

// Başlangıçtan bitişe en kısa yol (hamle) ya da yol yoksa null.
export function enKisaYol(lab) {
  return mesafeler(lab, lab.baslangic).get(anahtar(lab.bitis)) ?? null;
}

// Tohumlu rastgele sayı üreteci (mulberry32): aynı tohum, aynı labirent.
export function rastgele(tohum) {
  let a = tohum >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Çözülebilir rastgele labirent: geri izlemeli DFS ile bütün hücreleri bağlayan bir ağaç
// (Python'daki labirent.py gibi), üstüne `dongu` kadar fazladan geçit. Ağaç her hücreyi bağladığı
// için başlangıçtan bitişe her zaman yol vardır. Başlangıç verilmezse rastgele, bitiş verilmezse
// başlangıca en uzak hücrelerden biri seçilir.
export function rastgeleLabirent(n, tohum, { dongu = 3, baslangic = null, bitis = null } = {}) {
  const rng = rastgele(tohum);
  const sec = (dizi) => dizi[Math.floor(rng() * dizi.length)];
  const bas = baslangic ? [...baslangic] : [Math.floor(rng() * n), Math.floor(rng() * n)];
  const acikKenar = new Set();
  const ziyaret = new Set([anahtar(bas)]);
  const yigin = [bas];
  while (yigin.length) {
    const c = yigin[yigin.length - 1];
    const adaylar = YONLER.filter((y) => icinde(komsu(c, y), n) && !ziyaret.has(anahtar(komsu(c, y))));
    if (!adaylar.length) {
      yigin.pop();
      continue;
    }
    const y = sec(adaylar);
    const nb = komsu(c, y);
    acikKenar.add(kenarAnahtari(c, y, n));
    ziyaret.add(anahtar(nb));
    yigin.push(nb);
  }
  const kapali = tumKenarlar(n).filter((k) => !acikKenar.has(k));
  for (let s = 0; s < Math.min(dongu, kapali.length); s++) {
    const r = s + Math.floor(rng() * (kapali.length - s));
    [kapali[s], kapali[r]] = [kapali[r], kapali[s]];
    acikKenar.add(kapali[s]);
  }
  const lab = { n, duvarlar: new Set(tumKenarlar(n).filter((k) => !acikKenar.has(k))), baslangic: bas, bitis: null, tohum };
  if (bitis && !esit(bitis, bas)) {
    lab.bitis = [...bitis];
  } else {
    const d = mesafeler(lab, bas);
    const enUzak = Math.max(...d.values());
    lab.bitis = sec([...d.entries()].filter(([, v]) => v === enUzak).map(([k]) => k.split(',').map(Number)));
  }
  return lab;
}

// localStorage ve sayfa yenileme için düz JSON.
export function kodla(lab) {
  return { n: lab.n, duvarlar: [...lab.duvarlar].sort(), baslangic: [...lab.baslangic], bitis: [...lab.bitis], tohum: lab.tohum ?? null };
}

export function coz(veri) {
  if (!veri || typeof veri !== 'object') throw new Error('labirent verisi yok');
  const { n } = veri;
  if (!Number.isInteger(n) || n < 2 || n > 12) throw new Error('geçersiz boyut');
  const hucreMi = (c) => Array.isArray(c) && c.length === 2 && c.every(Number.isInteger) && icinde(c, n);
  if (!hucreMi(veri.baslangic) || !hucreMi(veri.bitis) || esit(veri.baslangic, veri.bitis)) {
    throw new Error('geçersiz başlangıç ya da bitiş');
  }
  const gecerli = new Set(tumKenarlar(n));
  if (!Array.isArray(veri.duvarlar) || !veri.duvarlar.every((k) => gecerli.has(k))) throw new Error('geçersiz duvar');
  return {
    n, duvarlar: new Set(veri.duvarlar), baslangic: [...veri.baslangic], bitis: [...veri.bitis],
    tohum: Number.isInteger(veri.tohum) ? veri.tohum : null,
  };
}

// Tahtada tıklanan noktaya en yakın iç kenar (esik: hücre boyunun oranı). Tahtanın dışı: null.
export function noktadanKenar(x, y, n, esik = 0.32) {
  const sutun = Math.floor(x);
  const satir = Math.floor(y);
  if (sutun < 0 || sutun >= n || satir < 0 || satir >= n) return null;
  const hucre = [sutun, n - 1 - satir];
  const fx = x - sutun;
  const fy = y - satir;
  const [yon, uzak] = [['B', fx], ['D', 1 - fx], ['K', fy], ['G', 1 - fy]].sort((p, q) => p[1] - q[1])[0];
  return { hucre, yon, kenar: uzak <= esik ? kenarAnahtari(hucre, yon, n) : null };
}

// Kenarın tahtadaki çizgisi (hücre boyu 1).
export function kenarCizgisi(kenar, n) {
  const [i, j, y] = kenar.split(',');
  const x = Number(i);
  const ust = n - 1 - Number(j);
  if (y === 'D') return { x1: x + 1, y1: ust, x2: x + 1, y2: ust + 1 };
  return { x1: x, y1: ust, x2: x + 1, y2: ust };
}
