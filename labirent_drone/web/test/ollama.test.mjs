// ollama.js: tarayıcıdan (ya da Node'dan) yerel Ollama'ya istek. fetch dışarıdan verilir.
import test from 'node:test';
import assert from 'node:assert/strict';
import { LLMHatasi, istekGovdesi } from '../cekirdek.js';
import { baglantiAciklamasi, ollamaCevaplayici, ollamaIsit, ollamaModeller, yerelSayfaMi } from '../ollama.js';

const cevap = (govde, durum = 200) => ({ ok: durum < 400, status: durum, json: async () => govde });

test('cevaplayıcı istek gövdesini /api/chat adresine yollar ve cevabı çözer', async () => {
  let giden;
  const fetch = async (url, init) => {
    giden = { url, init };
    return cevap({ message: { content: '{"hedef":"YENİ","yon":"GUNEY"}' }, eval_count: 9, total_duration: 5 });
  };
  const cevapla = ollamaCevaplayici({ url: 'http://127.0.0.1:11434/', model: 'qwen2.5:3b', fetch });
  const istek = { sistem: 'S', kullanici: 'U', izinli: ['K', 'G'], etiketler: ['YENİ', 'GEZİLDİ'] };
  const sinyal = new AbortController().signal;
  const c = await cevapla(istek, sinyal);
  assert.equal(giden.url, 'http://127.0.0.1:11434/api/chat');
  assert.equal(giden.init.method, 'POST');
  assert.equal(giden.init.signal, sinyal);
  assert.equal(giden.init.headers['Content-Type'], 'application/json');
  assert.deepEqual(JSON.parse(giden.init.body), istekGovdesi('qwen2.5:3b', 'S', 'U', ['K', 'G'], ['YENİ', 'GEZİLDİ'], 'bitis'));
  assert.equal(c.yon, 'G');
  assert.equal(c.hedef, 'YENİ');
  assert.deepEqual(c.sayac, { eval_count: 9, total_duration: 5 });
  assert.equal(typeof c.sure, 'number');
});

test('HTTP hatası, bağlantı hatası ve boş cevap LLMHatasi olur', async () => {
  const istek = { sistem: 'S', kullanici: 'U', izinli: ['K'], etiketler: ['YENİ'] };
  const dene = (fetch) => ollamaCevaplayici({ url: 'http://x', model: 'm', fetch })(istek, null);
  await assert.rejects(dene(async () => cevap({}, 404)), (e) => e instanceof LLMHatasi && e.message === 'Ollama HTTP 404');
  await assert.rejects(dene(async () => { throw new TypeError('Failed to fetch'); }),
    (e) => e instanceof LLMHatasi && e.message === 'Ollama bağlantısı: Failed to fetch');
  await assert.rejects(dene(async () => cevap({ done: true })), /Ollama cevabında mesaj yok/);
});

test('iptal edilen istek AbortError olarak kalır', async () => {
  const istek = { sistem: 'S', kullanici: 'U', izinli: ['K'], etiketler: ['YENİ'] };
  const fetch = async () => { throw new DOMException('iptal', 'AbortError'); };
  await assert.rejects(ollamaCevaplayici({ url: 'http://x', model: 'm', fetch })(istek, null), { name: 'AbortError' });
});

test('model listesi /api/tags adresinden okunur', async () => {
  let adres;
  const fetch = async (url) => { adres = url; return cevap({ models: [{ name: 'qwen2.5:3b' }, { name: 'llama3.2:1b' }] }); };
  assert.deepEqual(await ollamaModeller({ url: 'http://127.0.0.1:11434', fetch }), ['qwen2.5:3b', 'llama3.2:1b']);
  assert.equal(adres, 'http://127.0.0.1:11434/api/tags');
});

test('ısıtma isteği modeli belleğe yükler ve süreyi döndürür', async () => {
  let govde;
  const fetch = async (url, init) => { govde = JSON.parse(init.body); return cevap({ message: { content: 'M' } }); };
  const sure = await ollamaIsit({ url: 'http://x', model: 'qwen2.5:3b', fetch });
  assert.equal(typeof sure, 'number');
  assert.equal(govde.model, 'qwen2.5:3b');
  assert.equal(govde.options.num_predict, 1);
  assert.equal(govde.keep_alive, '30m');
});

test('yalnız localhost sayfası Ollama’ya bağlanabilir; açıklama bunu söyler', () => {
  assert.equal(yerelSayfaMi('localhost'), true);
  assert.equal(yerelSayfaMi('127.0.0.1'), true);
  assert.equal(yerelSayfaMi('[::1]'), true);
  assert.equal(yerelSayfaMi('claude.ai'), false);
  assert.equal(yerelSayfaMi(''), false); // file:// ile açılan sayfa
  assert.match(baglantiAciklamasi(new LLMHatasi('Ollama bağlantısı: Failed to fetch'), 'claude.ai'), /localhost/);
  assert.match(baglantiAciklamasi(new LLMHatasi('Ollama bağlantısı: Failed to fetch'), 'localhost'), /Ollama açık mı/);
  assert.match(baglantiAciklamasi(new LLMHatasi('Ollama HTTP 404'), 'localhost'), /ollama pull/);
});
