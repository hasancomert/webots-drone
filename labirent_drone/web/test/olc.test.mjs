import test from 'node:test';
import assert from 'node:assert/strict';
import { csvMetni, olc, tohumlariCoz } from '../arac/olc.mjs';

test('tohum listesi aralık ve virgülle yazılır', () => {
  assert.deepEqual(tohumlariCoz('1-3,7'), [1, 2, 3, 7]);
  assert.throws(() => tohumlariCoz('3-1'), /tohum/);
});

test('kural ve Trémaux her labirentte bitişe varır, satır alanları dolu', async () => {
  const { satirlar, kararlar } = await olc({ tohumlar: [1, 2, 3], yontemler: ['kural', 'tremaux'] });
  assert.equal(satirlar.length, 6);
  for (const s of satirlar) {
    assert.equal(s.basari, true);
    assert.ok(s.hamle >= s.en_kisa, `${s.yontem} ${s.tohum}`);
    assert.equal(s.sorulan, s.yontem === 'kural' ? s.kural : 0);
  }
  assert.equal(kararlar.length, satirlar.reduce((t, s) => t + s.hamle, 0));
});

test('dil modeli cevaplayıcısıyla model sayacı ve süre medyanı yazılır', async () => {
  const cevaplayici = async (istek) => ({ yon: istek.izinli[0], hedef: istek.etiketler[istek.izinli[0]], ham: '{}', sure: 0.5, sayac: {} });
  const { satirlar } = await olc({ tohumlar: [4], yontemler: ['llm'], cevaplayici, sure: 5 });
  const [s] = satirlar;
  assert.equal(s.basari, true);
  assert.ok(s.llm > 0);
  assert.equal(s.medyan_sure, 0.5);
  assert.equal(s.yedek, 0);
});

test('CSV başlığı satırlarla aynı sırada', () => {
  const metin = csvMetni([{ tohum: 1, yontem: 'kural', basari: true, neden: 'bitişe vardı' }]);
  const [baslik, satir] = metin.trim().split('\n');
  assert.equal(baslik, 'tohum,yontem,basari,neden');
  assert.equal(satir, '1,kural,true,bitişe vardı');
});
