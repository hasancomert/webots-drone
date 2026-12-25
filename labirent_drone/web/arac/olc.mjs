// Sitenin karar kodunu (kosu.js) Node'da rastgele labirentlerde toplu koşar ve CSV yazar.
// Dil modeli için Ollama açık olmalı. Örnek (web/ klasöründen):
//   node arac/olc.mjs --tohumlar 1-10 --yontemler kural,tremaux,llm --model qwen2.5:3b \
//     --sure 30 --cikti ../sonuclar/web_6x6.csv --kararlar ../sonuclar/web_6x6_kararlar.jsonl
import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { enKisaYol, rastgeleLabirent } from '../labirent.js';
import { KAYNAKLAR, Kosu } from '../kosu.js';
import { VARSAYILAN_ADRES, VARSAYILAN_MODEL, ollamaCevaplayici, ollamaIsit } from '../ollama.js';

export function tohumlariCoz(metin) {
  const tohumlar = [];
  for (const parca of String(metin).split(',')) {
    const [a, b = a] = parca.split('-').map((x) => Number(x.trim()));
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < 1 || b < a) throw new Error(`geçersiz tohum: ${parca}`);
    for (let t = a; t <= b; t++) tohumlar.push(t);
  }
  return tohumlar;
}

const medyan = (d) => {
  if (!d.length) return null;
  const x = [...d].sort((p, q) => p - q);
  return x.length % 2 ? x[(x.length - 1) / 2] : (x[x.length / 2 - 1] + x[x.length / 2]) / 2;
};
const yuvarla = (x, b = 2) => (x === null ? null : Number(x.toFixed(b)));

// Her (tohum, yöntem) için bir koşu. Satırlar CSV için, kararlar adım adım kayıt için.
export async function olc({ n = 6, tohumlar, yontemler, cevaplayici = null, sure = 10, ilerleme = null }) {
  const satirlar = [];
  const kararlar = [];
  for (const tohum of tohumlar) {
    const lab = rastgeleLabirent(n, tohum);
    for (const yontem of yontemler) {
      const t0 = performance.now();
      const kosu = new Kosu(lab, { yontem, sure, ...(yontem === 'llm' ? { cevaplayici } : {}) });
      while (!kosu.bitti) await kosu.adimAt();
      const k = kosu.kayitlar;
      const sureler = k.filter((x) => x.kaynak === 'llm').map((x) => x.sure);
      const satir = {
        tohum, yontem, basari: kosu.basari, hamle: k.length, en_kisa: enKisaYol(lab),
        gezilen: kosu.pilot.hafiza.ziyaret.size, sorulan: k.filter((x) => x.sor).length,
        ...kosu.sayac,
        medyan_sure: yuvarla(medyan(sureler)), en_uzun_sure: sureler.length ? yuvarla(Math.max(...sureler)) : null,
        sure_sn: yuvarla((performance.now() - t0) / 1000, 1), neden: kosu.neden,
      };
      satirlar.push(satir);
      for (const x of k) {
        kararlar.push({
          tohum, yontem, no: x.no, hucre: x.hucre, yon: x.yon, kaynak: x.kaynak, hedef: x.hedef ?? null,
          sure: x.kaynak === 'llm' ? yuvarla(x.sure) : null, sor: x.sor, aciklama: x.aciklama, gerekce: x.gerekce,
        });
      }
      ilerleme?.(satir);
    }
  }
  return { satirlar, kararlar };
}

export function csvMetni(satirlar) {
  const alanlar = Object.keys(satirlar[0]);
  const hucre = (v) => {
    const s = v === null || v === undefined ? '' : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [alanlar.join(','), ...satirlar.map((s) => alanlar.map((a) => hucre(s[a])).join(','))].join('\n') + '\n';
}

function argumanlar(argv) {
  const a = { tohumlar: '1-10', yontemler: 'kural,tremaux', model: VARSAYILAN_MODEL, adres: VARSAYILAN_ADRES, sure: '30', cikti: '', kararlar: '' };
  for (let i = 0; i < argv.length; i += 2) {
    const ad = argv[i].replace(/^--/, '');
    if (!(ad in a) || argv[i + 1] === undefined) throw new Error(`bilinmeyen ya da eksik argüman: ${argv[i]}`);
    a[ad] = argv[i + 1];
  }
  return a;
}

async function ana() {
  const a = argumanlar(process.argv.slice(2));
  const yontemler = a.yontemler.split(',').map((y) => y.trim());
  for (const y of yontemler) if (!['llm', 'kural', 'tremaux'].includes(y)) throw new Error(`bilinmeyen yöntem: ${y}`);
  let cevaplayici = null;
  if (yontemler.includes('llm')) {
    console.log(`${a.model} belleğe yükleniyor…`);
    console.log(`hazır (${(await ollamaIsit({ url: a.adres, model: a.model })).toFixed(1)} sn)`);
    cevaplayici = ollamaCevaplayici({ url: a.adres, model: a.model });
  }
  const { satirlar, kararlar } = await olc({
    tohumlar: tohumlariCoz(a.tohumlar), yontemler, cevaplayici, sure: Number(a.sure),
    ilerleme: (s) => console.log(`tohum ${s.tohum} ${s.yontem}: ${s.basari ? 'vardı' : 'varamadı'}, ${s.hamle} hamle `
      + `(en kısa ${s.en_kisa}), ${KAYNAKLAR.filter((k) => s[k]).map((k) => `${k} ${s[k]}`).join(', ')}`),
  });
  if (a.cikti) writeFileSync(a.cikti, csvMetni(satirlar));
  if (a.kararlar) writeFileSync(a.kararlar, kararlar.map((x) => JSON.stringify(x)).join('\n') + '\n');
  for (const y of yontemler) {
    const s = satirlar.filter((x) => x.yontem === y);
    const ort = (alan) => (s.reduce((t, x) => t + x[alan], 0) / s.length).toFixed(2);
    console.log(`${y}: ${s.filter((x) => x.basari).length}/${s.length} vardı, ort. ${ort('hamle')} hamle (en kısa ort. ${ort('en_kisa')})`);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  ana().catch((e) => {
    console.error(e.message);
    process.exitCode = 1;
  });
}
