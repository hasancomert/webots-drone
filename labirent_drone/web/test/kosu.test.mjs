// kosu.js: Pilot + labirent + karar veren (LLM, kural ya da Trémaux). Sitedeki koşu ve web/arac/olc.mjs bunu kullanır.
import test from 'node:test';
import assert from 'node:assert/strict';
import { Durduruldu, Kosu } from '../kosu.js';
import { bosLabirent, duvarAyarla, enKisaYol, kenarAnahtari, rastgeleLabirent } from '../labirent.js';

async function sonunaKadar(kosu) {
  while (!kosu.bitti) await kosu.adimAt();
  return kosu;
}

const toplam = (sayac) => Object.values(sayac).reduce((x, y) => x + y, 0);

test('kural yöntemi 200 rastgele labirentte bitişe varır', async () => {
  for (let t = 1; t <= 200; t++) {
    const lab = rastgeleLabirent(6, t);
    const k = await sonunaKadar(new Kosu(lab, { yontem: 'kural' }));
    assert.equal(k.basari, true, `tohum ${t}: ${k.neden}`);
    assert.deepEqual(k.hucre, lab.bitis);
    assert.equal(toplam(k.sayac), k.kayitlar.length);
    assert.ok(k.kayitlar.length >= enKisaYol(lab));
    assert.equal(k.sayac.llm + k.sayac.yedek, 0);
  }
});

test('Trémaux yöntemi 200 rastgele labirentte bitişe varır', async () => {
  for (let t = 1; t <= 200; t++) {
    const lab = rastgeleLabirent(6, t);
    const k = await sonunaKadar(new Kosu(lab, { yontem: 'tremaux' }));
    assert.equal(k.basari, true, `tohum ${t}: ${k.neden}`);
    assert.equal(k.sayac.tremaux + k.sayac.otomatik, k.kayitlar.length);
  }
});

test('LLM cevabı geçerliyse kaynak llm, istem bitiş sürümüyle', async () => {
  const istekler = [];
  const cevaplayici = async (istek) => {
    istekler.push(istek);
    return { yon: istek.izinli[0], hedef: 'YENİ', ham: '{}', sure: 0.01 };
  };
  const k = await sonunaKadar(new Kosu(rastgeleLabirent(6, 5), { yontem: 'llm', cevaplayici }));
  assert.equal(k.basari, true);
  assert.ok(k.sayac.llm > 0 && k.sayac.llm === istekler.length);
  assert.ok(istekler[0].sistem.includes('BİTİŞ hücresini'));
  assert.ok(istekler.every((i) => i.etiketler.every((e) => ['BİTİŞ', 'YENİ', 'GEZİLDİ', 'GEREKSİZ'].includes(e))));
  const llm = k.kayitlar.find((x) => x.kaynak === 'llm');
  assert.equal(llm.hedef, 'YENİ');
  assert.ok(llm.istem.startsWith('Konum: hücre'));
});

test('cevaplayıcı hata verirse karar yedeğe düşer ve drone yine varır', async () => {
  const cevaplayici = async () => { throw new Error('bağlantı yok'); };
  const k = await sonunaKadar(new Kosu(rastgeleLabirent(6, 9), { yontem: 'llm', cevaplayici }));
  assert.equal(k.basari, true);
  assert.equal(k.sayac.llm, 0);
  assert.ok(k.sayac.yedek > 0);
  assert.equal(k.kayitlar.find((x) => x.kaynak === 'yedek').gerekce,
    'bağlantı yok -> Güvenlik: en yakın keşfedilmemiş yön');
});

test('izinsiz yön seçilirse yedeğe düşer', async () => {
  const k = new Kosu(rastgeleLabirent(6, 2), { yontem: 'llm', cevaplayici: async () => ({ yon: 'X' }) });
  await sonunaKadar(k);
  assert.equal(k.basari, true);
  assert.ok(k.kayitlar.filter((x) => x.sor).every((x) => x.kaynak === 'yedek'));
  assert.match(k.kayitlar.find((x) => x.sor).gerekce, /^LLM izinsiz yön seçti -> /);
});

test('süre sınırında cevap gelmezse yedeğe düşer ve istek iptal edilir', async () => {
  let iptal = 0;
  const cevaplayici = (istek, sinyal) => new Promise((tamam) => {
    const z = setTimeout(() => tamam({ yon: istek.izinli[0] }), 500);
    sinyal.addEventListener('abort', () => { clearTimeout(z); iptal += 1; });
  });
  const k = new Kosu(rastgeleLabirent(6, 4), { yontem: 'llm', cevaplayici, sure: 0.02 });
  let kayit;
  do { kayit = await k.adimAt(); } while (!kayit.sor);
  assert.equal(kayit.kaynak, 'yedek');
  assert.match(kayit.gerekce, /^0,02 sn içinde cevap gelmedi -> Güvenlik/);
  assert.equal(iptal, 1);
});

test('kullanıcı durdurursa adım atılmaz, sonra aynı soru yeniden sorulur', async () => {
  const istemler = [];
  let bekle = false;
  let sorulunca = null;
  const cevaplayici = (istek) => {
    istemler.push(istek.kullanici);
    if (!bekle) return Promise.resolve({ yon: istek.izinli[0] });
    sorulunca();
    return new Promise(() => {}); // sinyali dinlemeyen bir cevaplayıcı da durdurulabilmeli
  };
  const k = new Kosu(rastgeleLabirent(6, 4), { yontem: 'llm', cevaplayici });
  while (istemler.length < 2) await k.adimAt(); // iki soru normal cevaplanır
  bekle = true;
  const denetci = new AbortController();
  sorulunca = () => setTimeout(() => denetci.abort(), 10);
  let hata = null;
  let once;
  while (!hata) { // sonraki soruya kadar adım at; soru gelince durdurulur
    once = k.kayitlar.length;
    try { await k.adimAt(denetci.signal); } catch (e) { hata = e; }
  }
  assert.ok(hata instanceof Durduruldu);
  assert.equal(k.kayitlar.length, once); // durdurulan adım kaydedilmedi
  bekle = false;
  const sonra = await k.adimAt();
  assert.equal(sonra.kaynak, 'llm');
  assert.equal(istemler.at(-1), istemler.at(-2)); // aynı hücrede aynı soru
});

test('bitişe yol yoksa koşu hatasız biter ve nedenini söyler', async () => {
  let lab = { ...bosLabirent(3), baslangic: [0, 0], bitis: [2, 2] };
  for (const [c, y] of [[[2, 2], 'B'], [[2, 2], 'G']]) lab = duvarAyarla(lab, kenarAnahtari(c, y, 3), true);
  assert.equal(enKisaYol(lab), null);
  for (const yontem of ['kural', 'tremaux']) {
    const k = await sonunaKadar(new Kosu(lab, { yontem }));
    assert.equal(k.basari, false, yontem);
    assert.match(k.neden, /bitişe yol yok/, yontem);
  }
  const k = await sonunaKadar(new Kosu(lab, { yontem: 'llm', cevaplayici: async (i) => ({ yon: i.izinli[0] }) }));
  assert.equal(k.basari, false);
  assert.match(k.neden, /bitişe yol yok/);
});

test('soruluyor bildirimi her soruda modelden önce gelir', async () => {
  const bildirilen = [];
  let cevaplanan = 0;
  const cevaplayici = async (istek) => {
    assert.equal(bildirilen.length, cevaplanan + 1); // bildirim cevaptan önce
    cevaplanan += 1;
    return { yon: istek.izinli[0] };
  };
  const soruluyor = (kayit) => bildirilen.push(kayit.istem);
  const k = await sonunaKadar(new Kosu(rastgeleLabirent(6, 5), { yontem: 'llm', cevaplayici, soruluyor }));
  assert.ok(bildirilen.length > 0);
  assert.deepEqual(bildirilen, k.kayitlar.filter((x) => x.kaynak === 'llm').map((x) => x.istem));
});
