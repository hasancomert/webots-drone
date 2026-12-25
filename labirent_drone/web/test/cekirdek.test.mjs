// cekirdek.js: Python'daki karar kodunun karşılığı. Python ile birebir aynılığı tests/test_web.py
// dener; burada bitiş hücresi (sitenin hedefi), istem metni ve cevap çözme denenir.
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  LLMHatasi, Pilot, Tremaux, anahtar, cevabiCoz, gereksizMi, hucreEtiketleri, istekGovdesi, kesifYonu,
  kullaniciMesaji, secenekOzeti, sistemMesaji, yararliYonler, yonBilgisi, yonRotasi,
} from '../cekirdek.js';

const a = (...yonler) => Object.fromEntries(['K', 'D', 'G', 'B'].map((y) => [y, yonler.includes(y)]));
const harita = (nesne) => new Map(Object.entries(nesne));

test('kesifYonu görülen bitişe önce gider', () => {
  const acik = harita({ '0,0': a('K', 'D') });
  assert.equal(kesifYonu(acik, [0, 0], 3, '1,0'), 'D');
  // bitiş bilinmiyorsa iki yön de keşfedilmemiş hücre: K, D, G, B sırasıyla ilki
  assert.equal(kesifYonu(acik, [0, 0], 3, null), 'K');
});

test('kesifYonu gidilecek yer kalmadıysa bitişe yol yok der', () => {
  const acik = harita({ '0,0': a('D'), '1,0': a('B') });
  assert.throws(() => kesifYonu(acik, [0, 0], 2, null, 'bitis'), /keşfedilecek kapı kalmadı: bitişe yol yok/);
  assert.throws(() => kesifYonu(acik, [0, 0], 2), /çıkışa yol yok/);
});

test('yonBilgisi tamamen gezilmiş kolu GEREKSİZ sayar', () => {
  // (0,0)'dan doğuya giden koridor (1,0) ve (2,0) gezildi, (2,0) çıkmaz
  const acik = harita({ '0,0': a('K', 'D'), '1,0': a('B', 'D'), '2,0': a('B') });
  assert.deepEqual(yonBilgisi(acik, [0, 0], 'D', 3), { kesif: null, cikis: null });
  assert.equal(gereksizMi(acik, [0, 0], 'D', 3), true);
  assert.deepEqual(yonBilgisi(acik, [0, 0], 'K', 3), { kesif: 1, cikis: null });
  assert.deepEqual(yararliYonler(acik, [0, 0], ['K', 'D'], 3), ['K']);
});

test('yonBilgisi bitişe açılan yönü çıkış sayar', () => {
  const acik = harita({ '0,0': a('K', 'D') });
  assert.deepEqual(yonBilgisi(acik, [0, 0], 'D', 3, '1,0'), { kesif: null, cikis: 1 });
});

test('yararliYonler hepsi gezilmişse hepsini döndürür', () => {
  const acik = harita({ '0,0': a('D'), '1,0': a('B', 'D'), '2,0': a('B') });
  assert.deepEqual(yararliYonler(acik, [1, 0], ['B', 'D'], 3), ['B', 'D']);
});

test('yonRotasi bilinen yoldan ilk keşif noktasına kadar gider', () => {
  // (0,0) -> doğu (1,0) -> kuzey (1,1): (1,1)'in kuzeyi hiç gidilmedi
  const acik = harita({ '0,0': a('D'), '1,0': a('B', 'K'), '1,1': a('G', 'K') });
  assert.deepEqual(yonRotasi(acik, [0, 0], 'D', 3), ['D', 'K']);
  assert.deepEqual(yonRotasi(acik, [1, 1], 'K', 3), ['K']); // komşu hiç gidilmedi
});

test('Pilot bitişi görünce sormadan oraya gider ve görev biter', () => {
  const p = new Pilot(3, [0, 0], 'llm', { hedef: 'bitis' });
  assert.deepEqual(p.adim(a('K', 'D'), [1, 0]),
    { sor: false, yonler: ['D'], kaynak: 'otomatik', aciklama: 'Bitiş görüldü: bitişe gidiyor' });
  p.ilerle('D');
  assert.equal(p.hafiza.bitti, true);
  assert.deepEqual(p.hafiza.hucre, [1, 0]);
});

test('Pilot dış duvardaki çıkışta Python metnini yazar', () => {
  const p = new Pilot(2, [0, 0], 'llm');
  assert.equal(p.adim(a('G', 'D')).aciklama, 'Çıkış görüldü: dışarı çıkıyor');
});

test('Pilot öbür yönler tamamen gezilince sormadan kalan yöne gider', () => {
  const p = new Pilot(5, [2, 1], 'llm', { hedef: 'bitis' });
  const yol = { '2,1': a('K', 'D'), '2,2': a('K', 'G'), '2,3': a('G') };
  const adimlar = [];
  for (const yon of ['K', 'K', 'G']) {
    adimlar.push(p.adim(yol[anahtar(p.hafiza.hucre)]));
    p.ilerle(yon);
  }
  assert.deepEqual(adimlar.map((x) => [x.sor, x.aciklama]), [
    [true, 'bütün açık yönler'], [true, 'bütün açık yönler'], [false, 'Çıkmaz: tek açık yön']]);
  assert.deepEqual(p.adim(yol['2,2']), {
    sor: false, yonler: ['G'], kaynak: 'otomatik',
    aciklama: 'Öbür yönler tamamen gezildi, bitiş orada olamaz: tek yön kaldı',
  });
});

test('Pilot iki hücre arasında gidip gelince güvenlik katmanı seçer', () => {
  const p = new Pilot(3, [1, 1], 'llm');
  const yol = { '1,1': a('K', 'G'), '1,2': a('G', 'D') };
  for (const yon of ['K', 'G', 'K', 'G']) {
    assert.equal(p.adim(yol[anahtar(p.hafiza.hucre)]).sor, true);
    p.ilerle(yon);
  }
  assert.deepEqual(p.adim(yol['1,1']), {
    sor: false, yonler: ['G'], kaynak: 'guvenlik',
    aciklama: 'Güvenlik: iki hücre arasında gidip geliyor, en yakın keşfedilmemiş yöne',
  });
});

test('Pilot bütçe dolunca hep güvenlik katmanıyla gider', () => {
  const p = new Pilot(3, [1, 1], 'llm', { butce: 2 });
  const yol = { '1,1': a('K', 'G'), '1,2': a('G', 'D') };
  for (const yon of ['K', 'G']) {
    p.adim(yol[anahtar(p.hafiza.hucre)]);
    p.ilerle(yon);
  }
  const adim = p.adim(yol['1,1']);
  assert.equal(adim.kaynak, 'guvenlik');
  assert.equal(adim.aciklama, 'Güvenlik: 2 hamlelik bütçe doldu, en yakın keşfedilmemiş yöne');
  assert.equal(p.guvenlikModu, true);
});

test('Pilot gereksiz yönü sormaz ve elenen yönü açıklamada yazar', () => {
  // (1,1)'in batısındaki (0,1) gezildi ve çıkmaz; kuzey ve doğu hiç gidilmedi
  const p = new Pilot(3, [0, 1], 'llm');
  p.adim(a('D'));
  p.ilerle('D');
  const adim = p.adim(a('K', 'D', 'B'));
  assert.deepEqual(adim, { sor: true, yonler: ['K', 'D'], kaynak: '', aciklama: 'BATI tamamen gezildi, sorulmadı' });
});

test('Trémaux bitişi görünce çıkar', () => {
  const t = new Tremaux(3, [0, 0], 'bitis');
  t.gozlem(a('K', 'D'), [1, 0]);
  assert.deepEqual(t.secenekler(), { tur: 'cikis', izinli: ['D'], kural: 'Bitiş görünüyor' });
  t.ilerle('D');
  assert.equal(t.bitti, true);
});

test('Trémaux bitişe yol yoksa bunu söyler', () => {
  const p = new Pilot(2, [0, 0], 'klasik', { hedef: 'bitis' });
  const yol = { '0,0': a('D'), '1,0': a('B') };
  assert.throws(() => {
    for (let i = 0; i < 10; i++) {
      const adim = p.adim(yol[anahtar(p.hafiza.hucre)]);
      p.ilerle(adim.yonler[0]);
    }
  }, /bütün girişler iki kez geçildi: bitişe yol yok/);
});

test('sistem mesajı Python sürümüyle aynı (dış duvardaki çıkış)', () => {
  assert.equal(sistemMesaji(5),
    "Sen bir keşif drone'unun karar birimisin. 5x5 hücrelik bir labirentin içindesin ve dış duvardaki "
    + 'tek ÇIKIŞI arıyorsun. İç duvarların yerini bilmiyorsun; gezdiğin hücrelerden bir harita çıkarıyorsun. '
    + 'Her hücrede gidebileceğin yönler etiketli verilir (duvarlar listede yoktur); hangisine gideceğine sen '
    + 'karar verirsin. Amacın çıkışa olabildiğince az hamleyle ulaşmak.\n'
    + 'Etiketler: ÇIKIŞ = o taraf labirentin dışı. YENİ = hiç gidilmemiş hücre. GEZİLDİ = daha önce gidildi '
    + 'ama o yolun ötesinde keşfedilmemiş yer ya da bilinen çıkış var. GEREKSİZ = o taraf tamamen gezildi, '
    + 'orada keşfedilecek yer kalmadı.\n'
    + 'Çıkış yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir.\n'
    + 'Cevabını yalnız JSON olarak ver: {"hedef": "...", "yon": "..."}. Önce "hedef"e gitmek istediğin '
    + 'yerin etiketini (ÇIKIŞ, YENİ, GEZİLDİ ya da GEREKSİZ), sonra "yon"a o etiketli seçeneğin yönünü yaz.');
});

test('sitenin sistem mesajı hedefi bitiş hücresi olarak anlatır', () => {
  const m = sistemMesaji(6, 'bitis');
  for (const parca of ['6x6 hücrelik', 've tek BİTİŞ hücresini arıyorsun.', 'Amacın bitişe olabildiğince',
    'BİTİŞ = o taraf bitiş hücresi.', 'bilinen bitiş var.', 'Bitiş yalnız keşfedilmemiş yerlerde olabilir',
    '(BİTİŞ, YENİ, GEZİLDİ ya da GEREKSİZ)']) {
    assert.ok(m.includes(parca), parca);
  }
  assert.ok(!m.includes('ÇIKIŞ') && !m.includes('dış duvar'));
});

test('istem seçenekleri etiketleriyle yazar', () => {
  const p = new Pilot(5, [2, 1], 'llm', { hedef: 'bitis' });
  const yol = { '2,1': a('K', 'D'), '2,2': a('K', 'G', 'D') };
  p.adim(yol['2,1']);
  p.ilerle('K');
  p.adim(yol['2,2']);
  const durum = p.durum();
  assert.equal(kullaniciMesaji(durum, 'bitis'), [
    'Konum: hücre (2,2), labirent 5x5. Ziyaret edilen hücre: 2/25.',
    'Seçenekler:',
    '- KUZEY: YENİ: hiç gidilmemiş hücre',
    '- DOGU: YENİ: hiç gidilmemiş hücre',
    '- GUNEY: GEZİLDİ (geldiğin yön): 1 kez gidildi, o yoldan 2 hamlede keşfedilmemiş bir yere varılır',
    'Hangi yönü seçiyorsun?',
  ].join('\n'));
  assert.deepEqual(hucreEtiketleri(durum, 'bitis'), ['YENİ', 'GEZİLDİ']);
  assert.equal(secenekOzeti(durum.secenekler[2], 'bitis'), 'GEZİLDİ · 1 kez gidildi (geldiği yön) · yeni yere 2 hamle');
});

test('istek gövdesi hedefi ve yönü şemayla sınırlar', () => {
  const g = istekGovdesi('qwen2.5:3b', 'S', 'U', ['K', 'G'], ['YENİ', 'GEZİLDİ']);
  assert.deepEqual(g, {
    model: 'qwen2.5:3b',
    messages: [{ role: 'system', content: 'S' }, { role: 'user', content: 'U' }],
    stream: false,
    format: {
      type: 'object',
      properties: { hedef: { type: 'string', enum: ['YENİ', 'GEZİLDİ'] }, yon: { type: 'string', enum: ['KUZEY', 'GUNEY'] } },
      required: ['hedef', 'yon'],
    },
    options: { temperature: 0, num_predict: 80, seed: 0 },
    keep_alive: '30m',
  });
  assert.deepEqual(istekGovdesi('m', 'S', 'U', ['K'], null, 'bitis').format.properties.hedef.enum,
    ['BİTİŞ', 'YENİ', 'GEZİLDİ', 'GEREKSİZ']);
});

test('cevabiCoz JSON cevabından yönü ve hedefi alır', () => {
  assert.deepEqual(cevabiCoz('{"hedef": "YENİ", "yon": "GUNEY"}', ['K', 'G']),
    { yon: 'G', hedef: 'YENİ', ham: '{"hedef": "YENİ", "yon": "GUNEY"}' });
  assert.equal(cevabiCoz('<think>{"yon": "BATI"}</think>{"hedef":"YENİ","yon":"KUZEY"}', ['K']).yon, 'K');
  assert.equal(cevabiCoz('Cevap: {"yon": "dogu"} tamam', ['D']).yon, 'D');
});

test('cevabiCoz geçersiz cevapta LLMHatasi verir', () => {
  assert.throws(() => cevabiCoz('{"yon": "BATI"}', ['K']), (e) => e instanceof LLMHatasi && /izinsiz yön/.test(e.message));
  assert.throws(() => cevabiCoz('bilmiyorum', ['K']), /cevap JSON değil/);
  assert.throws(() => cevabiCoz('[1, 2]', ['K']), /JSON nesnesi değil/);
  assert.throws(() => cevabiCoz('{"yon": "__proto__"}', ['K']), /izinsiz yön/);
});
