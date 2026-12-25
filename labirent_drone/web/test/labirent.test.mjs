// labirent.js: sitenin düzenlenebilir ızgarası, çözülebilirlik denetimi ve rastgele labirent üretici.
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  acikMi, bosLabirent, coz, duvarAyarla, enKisaYol, gozlem, kenarAnahtari, kenarCizgisi, kodla, mesafeler,
  noktadanKenar, rastgeleLabirent, tumKenarlar,
} from '../labirent.js';

test('kenar anahtarı iki taraftan aynı, dış duvarda yok', () => {
  assert.equal(kenarAnahtari([2, 3], 'D', 6), kenarAnahtari([3, 3], 'B', 6));
  assert.equal(kenarAnahtari([2, 3], 'K', 6), kenarAnahtari([2, 4], 'G', 6));
  assert.equal(kenarAnahtari([0, 0], 'B', 6), null);
  assert.equal(kenarAnahtari([5, 5], 'K', 6), null);
  assert.equal(tumKenarlar(6).length, 60);
});

test('boş labirentte dış duvarlar kapalı, iç kenarlar açık', () => {
  const lab = bosLabirent(6);
  assert.equal(acikMi(lab, [0, 0], 'B'), false);
  assert.equal(acikMi(lab, [0, 0], 'G'), false);
  assert.equal(acikMi(lab, [0, 0], 'D'), true);
  assert.equal(enKisaYol(lab), 10); // (0,0) -> (5,5)
});

test('duvar koyup kaldırmak çözülebilirliği değiştirir', () => {
  let lab = bosLabirent(3);
  lab = { ...lab, baslangic: [0, 0], bitis: [2, 0] };
  assert.equal(enKisaYol(lab), 2);
  for (let j = 0; j < 3; j++) lab = duvarAyarla(lab, kenarAnahtari([0, j], 'D', 3), true);
  assert.equal(enKisaYol(lab), null);
  lab = duvarAyarla(lab, kenarAnahtari([0, 2], 'D', 3), false);
  assert.equal(enKisaYol(lab), 6);
});

test('gözlem açık tarafları ve aradaki taraf açıksa bitişi verir', () => {
  let lab = { ...bosLabirent(3), baslangic: [0, 0], bitis: [1, 0] };
  assert.deepEqual(gozlem(lab, [0, 0]), { acik: { K: true, D: true, G: false, B: false }, bitis: [1, 0] });
  lab = duvarAyarla(lab, kenarAnahtari([0, 0], 'D', 3), true);
  assert.deepEqual(gozlem(lab, [0, 0]), { acik: { K: true, D: false, G: false, B: false }, bitis: null });
});

test('rastgele labirent tohuma göre aynı ve hep çözülebilir', () => {
  assert.deepEqual(kodla(rastgeleLabirent(6, 7)), kodla(rastgeleLabirent(6, 7)));
  assert.notDeepEqual(kodla(rastgeleLabirent(6, 7)), kodla(rastgeleLabirent(6, 8)));
  for (let t = 1; t <= 300; t++) {
    const lab = rastgeleLabirent(6, t);
    assert.ok(enKisaYol(lab) > 0, `tohum ${t}`);
    // her hücreye ulaşılır (ağaç + döngü)
    assert.equal(mesafeler(lab, lab.baslangic).size, 36, `tohum ${t}`);
    // açık iç kenar sayısı: ağaçta 35, üstüne 3 döngü geçidi
    assert.equal(60 - lab.duvarlar.size, 38, `tohum ${t}`);
  }
});

test('rastgele labirentte bitiş başlangıca en uzak hücrelerden biri', () => {
  for (let t = 1; t <= 50; t++) {
    const lab = rastgeleLabirent(6, t);
    const d = mesafeler(lab, lab.baslangic);
    assert.equal(enKisaYol(lab), Math.max(...d.values()), `tohum ${t}`);
  }
});

test('rastgele labirent istenen başlangıç ve bitişi korur', () => {
  const lab = rastgeleLabirent(6, 3, { baslangic: [0, 5], bitis: [5, 0] });
  assert.deepEqual(lab.baslangic, [0, 5]);
  assert.deepEqual(lab.bitis, [5, 0]);
  assert.ok(enKisaYol(lab) >= 10);
});

test('kodla ve coz birbirinin tersi; bozuk veri reddedilir', () => {
  const lab = rastgeleLabirent(6, 11);
  assert.deepEqual(kodla(coz(JSON.parse(JSON.stringify(kodla(lab))))), kodla(lab));
  assert.throws(() => coz({ n: 6, duvarlar: ['9,9,D'], baslangic: [0, 0], bitis: [1, 1] }));
  assert.throws(() => coz({ n: 6, duvarlar: [], baslangic: [0, 0], bitis: [0, 0] }));
  assert.throws(() => coz({ n: 6, duvarlar: [], baslangic: [0, 6], bitis: [0, 0] }));
  assert.throws(() => coz(null));
});

test('noktadanKenar tıklanan yere en yakın iç kenarı bulur', () => {
  // ekran koordinatı: hücre boyu 1, y aşağı doğru artar; 6x6'da üst satır j=5
  assert.deepEqual(noktadanKenar(0.95, 0.5, 6), { hucre: [0, 5], yon: 'D', kenar: '0,5,D' });
  assert.deepEqual(noktadanKenar(0.5, 0.97, 6), { hucre: [0, 5], yon: 'G', kenar: '0,4,K' });
  assert.equal(noktadanKenar(0.5, 0.5, 6).kenar, null); // hücrenin ortası
  assert.equal(noktadanKenar(0.03, 0.5, 6).kenar, null); // dış duvar düzenlenmez
  assert.equal(noktadanKenar(6.2, 0.5, 6), null); // tahtanın dışı
});

test('kenar çizgisi duvarın tahtadaki yerini verir', () => {
  assert.deepEqual(kenarCizgisi('0,5,D', 6), { x1: 1, y1: 0, x2: 1, y2: 1 });
  assert.deepEqual(kenarCizgisi('2,0,K', 6), { x1: 2, y1: 5, x2: 3, y2: 5 });
});
