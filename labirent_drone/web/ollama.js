// Yerel Ollama istemcisi (tarayıcıda ve Node'da). karar.py'deki OllamaIstemcisi'nin karşılığı.
//
// Tarayıcı, sayfanın açıldığı adresten (köken) başka bir adrese istek atınca Ollama'nın izin
// vermesi gerekir. Ollama varsayılan olarak yalnız localhost / 127.0.0.1 kökenlerine izin verir
// (denendi: http://localhost:8000 ve http://127.0.0.1:5500 izinli; claude.ai, github.io ve
// dosyadan açılan sayfa "null" reddedildi). Bu yüzden LLM modu, site bu bilgisayarda
// web/sunucu.py ile açılınca çalışır.
import { LLMHatasi, cevabiCoz, istekGovdesi } from './cekirdek.js';

export const VARSAYILAN_ADRES = 'http://127.0.0.1:11434';
export const VARSAYILAN_MODEL = 'qwen2.5:3b';
const SAYACLAR = ['total_duration', 'load_duration', 'prompt_eval_count', 'prompt_eval_duration', 'eval_count', 'eval_duration'];

const simdi = () => performance.now() / 1000;
// window.fetch, window'dan ayrı çağrılırsa tarayıcı "Illegal invocation" hatası verir; sarmalanır.
const tarayiciFetch = (...argumanlar) => globalThis.fetch(...argumanlar);

async function gonder(fetch, url, yol, govde, sinyal) {
  let cevap;
  try {
    cevap = await fetch(url.replace(/\/+$/, '') + yol, govde === null ? { method: 'GET', signal: sinyal } : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde), signal: sinyal,
    });
  } catch (e) {
    if (e?.name === 'AbortError') throw e;
    throw new LLMHatasi(`Ollama bağlantısı: ${e?.message || e}`);
  }
  if (!cevap.ok) throw new LLMHatasi(`Ollama HTTP ${cevap.status}`);
  try {
    return await cevap.json();
  } catch {
    throw new LLMHatasi('Ollama cevabı okunamadı');
  }
}

// Kosu'nun beklediği cevaplayıcı: (istek, sinyal) => {yon, hedef, ham, sure, sayac}
export function ollamaCevaplayici({ url = VARSAYILAN_ADRES, model = VARSAYILAN_MODEL, fetch = tarayiciFetch } = {}) {
  return async (istek, sinyal) => {
    const t0 = simdi();
    const govde = istekGovdesi(model, istek.sistem, istek.kullanici, istek.izinli, istek.etiketler, 'bitis');
    const veri = await gonder(fetch, url, '/api/chat', govde, sinyal);
    const metin = veri?.message?.content;
    if (typeof metin !== 'string') throw new LLMHatasi('Ollama cevabında mesaj yok');
    const c = cevabiCoz(metin, istek.izinli);
    c.sure = simdi() - t0;
    c.sayac = Object.fromEntries(SAYACLAR.filter((k) => k in veri).map((k) => [k, veri[k]]));
    return c;
  };
}

// Yüklü modellerin adları.
export async function ollamaModeller({ url = VARSAYILAN_ADRES, fetch = tarayiciFetch, sinyal = null } = {}) {
  const veri = await gonder(fetch, url, '/api/tags', null, sinyal);
  return (veri?.models || []).map((m) => m.name);
}

// Modeli belleğe yükler (ilk karar yavaş olmasın). Süreyi (sn) döndürür.
export async function ollamaIsit({ url = VARSAYILAN_ADRES, model = VARSAYILAN_MODEL, fetch = tarayiciFetch, sinyal = null } = {}) {
  const t0 = simdi();
  await gonder(fetch, url, '/api/chat', {
    model, messages: [{ role: 'user', content: 'merhaba' }], stream: false, options: { num_predict: 1 }, keep_alive: '30m',
  }, sinyal);
  return simdi() - t0;
}

export function yerelSayfaMi(hostname) {
  return ['localhost', '127.0.0.1', '[::1]', '::1'].includes(hostname);
}

// Bağlantı hatasını kullanıcıya ne yapacağını söyleyen bir cümleye çevirir.
export function baglantiAciklamasi(hata, hostname, model = VARSAYILAN_MODEL) {
  const mesaj = hata?.message || String(hata);
  if (/HTTP 404/.test(mesaj)) return `Ollama çalışıyor ama ${model} yüklü değil. Terminalde: ollama pull ${model}`;
  if (/bağlantısı/.test(mesaj)) {
    if (!yerelSayfaMi(hostname)) {
      return 'Bu sayfa bilgisayarındaki Ollama’ya bağlanamaz: tarayıcı, başka bir adresten açılan sayfanın '
        + 'yerel Ollama’ya istek atmasına izin vermiyor. LLM modu için siteyi kendi bilgisayarında '
        + 'web/sunucu.py ile aç (localhost). Kural ve Trémaux modları burada da çalışır.';
    }
    return 'Ollama’ya ulaşılamadı. Ollama açık mı? (Windows’ta görev çubuğundaki lama simgesi; '
      + 'terminalde: ollama serve) Adres doğru mu?';
  }
  return mesaj;
}
