// Sitenin arayüzü: labirent düzenleyici (duvar, başlangıç, bitiş, geri al, rastgele labirent),
// koşu kontrolü, karar paneli ve karar günlüğü. Karar mantığı kosu.js / cekirdek.js'tedir.
import { YONLER, YON_TR, icinde, komsu, secenekOzeti } from './cekirdek.js';
import {
  coz, duvarAyarla, enKisaYol, esit, kenarAnahtari, kenarCizgisi, kodla, noktadanKenar, rastgeleLabirent,
} from './labirent.js';
import { Durduruldu, Kosu } from './kosu.js';
import {
  VARSAYILAN_ADRES, VARSAYILAN_MODEL, baglantiAciklamasi, ollamaCevaplayici, ollamaIsit, ollamaModeller, yerelSayfaMi,
} from './ollama.js';

{
  const N = 6;
  const H = 100; // hücre boyu (SVG birimi)
  const VARSAYILAN_TOHUM = 10;
  const DEPO = 'labirent-drone-web';
  const SVG = 'http://www.w3.org/2000/svg';
  const HIZ = { yavas: 900, normal: 450, hizli: 160, aninda: 0 };
  const MODLAR = ['llm', 'kural', 'tremaux'];
  const AD = { llm: 'Model', kural: 'Kural', yedek: 'Yedek', otomatik: 'Otomatik', guvenlik: 'Güvenlik', tremaux: 'Trémaux' };
  const SAYAC_SIRASI = { llm: ['llm', 'otomatik', 'yedek', 'guvenlik'], kural: ['kural', 'otomatik', 'guvenlik'], tremaux: ['tremaux', 'otomatik'] };
  const ISITMA_OMRU = 25 * 60 * 1000; // Ollama modeli 30 dk boş kalınca bellekten atar
  const $ = (id) => document.getElementById(id);
  const yerel = yerelSayfaMi(location.hostname);
  const tahta = $('tahta');
  const katman = {};

  const s = {
    lab: null,
    arac: 'duvar',
    gecmis: [],
    imlec: [0, 0],
    ayar: { mod: yerel ? 'llm' : 'kural', adres: VARSAYILAN_ADRES, model: VARSAYILAN_MODEL, sure: 10, hiz: 'normal', koru: false },
    evre: 'duzen', // duzen | hazirlaniyor | kosuyor | duraklatildi | bitti
    adimda: false, // tek bir hamle sürüyor (modelin cevabı bekleniyor olabilir)
    kosu: null,
    denetci: null,
    isitilan: '',
    isitilanZaman: 0,
    aci: 0,
    surukle: null,
    bekleme: null,
    uyariZamani: null,
  };

  const sayi = (x, basamak = 1) => Number(x).toFixed(basamak).replace('.', ',');
  const medyan = (d) => {
    const x = [...d].sort((a, b) => a - b);
    return x.length % 2 ? x[(x.length - 1) / 2] : (x[x.length / 2 - 1] + x[x.length / 2]) / 2;
  };
  const uyu = (ms) => new Promise((tamam) => { setTimeout(tamam, ms); });
  const merkez = (c) => [c[0] * H + H / 2, (N - 1 - c[1]) * H + H / 2];
  const hucreYazi = (c) => `(${c[0]},${c[1]})`;
  const kilitli = () => ['hazirlaniyor', 'kosuyor', 'duraklatildi'].includes(s.evre);

  function el(ad, nitelik = {}, ebeveyn = null) {
    const e = document.createElementNS(SVG, ad);
    for (const [k, v] of Object.entries(nitelik)) e.setAttribute(k, v);
    if (ebeveyn) ebeveyn.appendChild(e);
    return e;
  }

  function html(ad, sinif = '', metin = '') {
    const e = document.createElement(ad);
    if (sinif) e.className = sinif;
    if (metin) e.textContent = metin;
    return e;
  }

  // ------------------------------------------------------------ kayıt

  function kaydet() {
    try {
      localStorage.setItem(DEPO, JSON.stringify({ lab: kodla(s.lab), ayar: s.ayar }));
    } catch { /* depolama kapalı olabilir */ }
  }

  function ayarlariAl(a) {
    if (!a || typeof a !== 'object') return;
    if (MODLAR.includes(a.mod)) s.ayar.mod = a.mod;
    if (typeof a.adres === 'string' && a.adres.trim()) s.ayar.adres = a.adres.trim();
    if (typeof a.model === 'string' && a.model.trim()) s.ayar.model = a.model.trim();
    if (Number.isFinite(a.sure) && a.sure >= 2 && a.sure <= 120) s.ayar.sure = a.sure;
    if (a.hiz in HIZ) s.ayar.hiz = a.hiz;
    s.ayar.koru = a.koru === true;
  }

  function yukle(veri) {
    let kayit = veri && veri.lab ? veri : null;
    if (!kayit) {
      try {
        kayit = JSON.parse(localStorage.getItem(DEPO) || 'null');
      } catch {
        kayit = null;
      }
    }
    try {
      s.lab = coz(kayit.lab);
      if (s.lab.n !== N) throw new Error('boyut');
    } catch {
      s.lab = rastgeleLabirent(N, VARSAYILAN_TOHUM);
    }
    ayarlariAl(kayit?.ayar);
  }

  // ------------------------------------------------------------ tahta

  function duvarCiz(g, x1, y1, x2, y2) {
    el('line', { class: 'duvar', x1, y1, x2, y2 }, g);
    el('line', { class: 'duvar-ust', x1, y1, x2, y2 }, g);
  }

  function tahtaKur() {
    tahta.replaceChildren();
    el('rect', { class: 'taban', x: 0, y: 0, width: N * H, height: N * H }, tahta);
    const izgara = el('g', {}, tahta);
    for (let k = 1; k < N; k++) {
      el('line', { class: 'izgara', x1: k * H, y1: 0, x2: k * H, y2: N * H }, izgara);
      el('line', { class: 'izgara', x1: 0, y1: k * H, x2: N * H, y2: k * H }, izgara);
    }
    for (const ad of ['boya', 'sis', 'noktalar', 'duvarlar']) katman[ad] = el('g', {}, tahta);
    const dis = el('g', {}, tahta);
    const u = N * H;
    for (const [x1, y1, x2, y2] of [[0, 0, u, 0], [u, 0, u, u], [u, u, 0, u], [0, u, 0, 0]]) duvarCiz(dis, x1, y1, x2, y2);
    const direkler = el('g', {}, tahta);
    for (let a = 0; a <= N; a++) {
      for (let b = 0; b <= N; b++) el('rect', { class: 'direk', x: a * H - 9, y: b * H - 9, width: 18, height: 18, rx: 3 }, direkler);
    }
    katman.onizleme = el('g', {}, tahta);
    katman.imlec = el('rect', { class: 'imlec', width: H - 18, height: H - 18, rx: 12, visibility: 'hidden' }, tahta);
    droneKur();
  }

  function droneKur() {
    const d = el('g', { id: 'drone' }, tahta);
    el('title', {}, d).textContent = 'Drone';
    const ic = el('g', { id: 'drone-ic' }, d);
    el('circle', { class: 'halka', r: 43 }, ic);
    el('line', { class: 'kol', x1: -24, y1: -24, x2: 24, y2: 24 }, ic);
    el('line', { class: 'kol', x1: 24, y1: -24, x2: -24, y2: 24 }, ic);
    for (const [x, y] of [[-24, -24], [24, -24], [24, 24], [-24, 24]]) {
      const r = el('g', { transform: `translate(${x} ${y})` }, ic);
      el('circle', { class: 'rotor-disk', r: 15 }, r);
      const p = el('g', { class: 'pervane' }, r);
      el('rect', { x: -14, y: -2.5, width: 28, height: 5, rx: 2.5 }, p);
    }
    el('rect', { class: 'govde', x: -12, y: -15, width: 24, height: 30, rx: 8 }, ic);
    el('path', { class: 'burun', d: 'M0 -28 L8 -16 L-8 -16 Z' }, ic);
  }

  function droneKoy(c, yon = null, animasyon = true) {
    const d = $('drone');
    const [x, y] = merkez(c);
    d.style.setProperty('--gecis', animasyon ? `${Math.min(HIZ[s.ayar.hiz], 420)}ms` : '0ms');
    d.style.transform = `translate(${x}px, ${y}px)`;
    const ic = $('drone-ic');
    if (yon) {
      const hedef = { K: 0, D: 90, G: 180, B: 270 }[yon];
      s.aci += ((((hedef - s.aci) % 360) + 540) % 360) - 180;
    } else {
      s.aci = 0;
    }
    ic.style.transition = animasyon ? '' : 'none';
    ic.style.transform = `rotate(${s.aci}deg)`;
  }

  function noktalarCiz() {
    const g = katman.noktalar;
    g.replaceChildren();
    const [bx, by] = merkez(s.lab.baslangic);
    const ped = el('g', { transform: `translate(${bx} ${by})` }, g);
    el('title', {}, ped).textContent = 'Başlangıç';
    el('rect', { class: 'ped-zemin', x: -36, y: -36, width: 72, height: 72, rx: 12 }, ped);
    el('circle', { class: 'ped-cember', r: 26 }, ped);
    el('text', { class: 'ped-yazi', x: 0, y: 12, 'text-anchor': 'middle' }, ped).textContent = 'H';
    const [fx, fy] = merkez(s.lab.bitis);
    const bayrak = el('g', { transform: `translate(${fx} ${fy})` }, g);
    el('title', {}, bayrak).textContent = 'Bitiş';
    el('rect', { class: 'bitis-zemin', x: -36, y: -36, width: 72, height: 72, rx: 12 }, bayrak);
    el('line', { class: 'bayrak-direk', x1: -15, y1: 25, x2: -15, y2: -25 }, bayrak);
    el('rect', { class: 'bayrak-beyaz', x: -13, y: -25, width: 30, height: 20 }, bayrak);
    for (const [x, y] of [[-13, -25], [7, -25], [-3, -15]]) el('rect', { class: 'bayrak-kare', x, y, width: 10, height: 10 }, bayrak);
  }

  function labCiz() {
    const g = katman.duvarlar;
    g.replaceChildren();
    for (const k of s.lab.duvarlar) {
      const c = kenarCizgisi(k, N);
      duvarCiz(g, c.x1 * H, c.y1 * H, c.x2 * H, c.y2 * H);
    }
    noktalarCiz();
    cozulebilirlikYaz();
  }

  function izCiz() {
    katman.boya.replaceChildren();
    katman.sis.replaceChildren();
    const k = s.kosu;
    if (!k) return;
    const z = k.pilot.hafiza.ziyaret;
    for (let i = 0; i < N; i++) {
      for (let j = 0; j < N; j++) {
        const x = i * H;
        const y = (N - 1 - j) * H;
        const kez = z.get(`${i},${j}`) || 0;
        if (kez) el('rect', { class: kez > 1 ? 'boya-2' : 'boya-1', x: x + 14, y: y + 14, width: H - 28, height: H - 28, rx: 12 }, katman.boya);
        else if (!(k.basari && esit([i, j], k.lab.bitis))) el('rect', { class: 'sis', x, y, width: H, height: H }, katman.sis);
      }
    }
  }

  function cozulebilirlikYaz() {
    if (s.uyariZamani) return;
    const d = enKisaYol(s.lab);
    const p = $('cozulebilir');
    const tohum = s.lab.tohum !== null ? `Rastgele labirent, tohum ${s.lab.tohum}. ` : '';
    if (d === null) {
      p.textContent = `${tohum}Bitişe yol yok: başlangıçtan bitişe açık bir geçit dizisi bulunmuyor. Bir duvarı kaldır.`;
      p.className = 'durum-satiri kotu';
    } else {
      p.textContent = `${tohum}Çözülebilir: en kısa yol ${d} hamle.`;
      p.className = 'durum-satiri iyi';
    }
  }

  function uyar(metin) {
    const p = $('cozulebilir');
    p.textContent = metin;
    p.className = 'durum-satiri kotu';
    clearTimeout(s.uyariZamani);
    s.uyariZamani = setTimeout(() => {
      s.uyariZamani = null;
      cozulebilirlikYaz();
    }, 2600);
  }

  function imlecCiz(gorunur) {
    const r = katman.imlec;
    r.setAttribute('visibility', gorunur ? 'visible' : 'hidden');
    const [x, y] = merkez(s.imlec);
    r.setAttribute('x', x - (H - 18) / 2);
    r.setAttribute('y', y - (H - 18) / 2);
  }

  function onizle(nokta) {
    const g = katman.onizleme;
    g.replaceChildren();
    if (!nokta || kilitli()) return;
    if (s.arac === 'duvar') {
      if (!nokta.kenar) return;
      const c = kenarCizgisi(nokta.kenar, N);
      el('line', {
        class: `onizleme ${s.lab.duvarlar.has(nokta.kenar) ? 'sil' : 'ekle'}`, x1: c.x1 * H, y1: c.y1 * H, x2: c.x2 * H, y2: c.y2 * H,
      }, g);
    } else {
      const [x, y] = merkez(nokta.hucre);
      el('rect', { class: 'hucre-onizleme', x: x - 42, y: y - 42, width: 84, height: 84, rx: 14 }, g);
    }
  }

  // ------------------------------------------------------------ düzenleme

  function gecmiseEkle() {
    s.gecmis.push(kodla(s.lab));
    if (s.gecmis.length > 100) s.gecmis.shift();
  }

  function duzenlendi() {
    if (s.evre === 'bitti') sifirla();
    labCiz();
    droneKoy(s.lab.baslangic, null, false);
    dugmeleriGuncelle();
    kaydet();
  }

  function kenarUygula(kenar, var_) {
    s.lab = { ...duvarAyarla(s.lab, kenar, var_), tohum: null };
    duzenlendi();
  }

  function noktaKoy(hucre) {
    const tur = s.arac;
    const diger = tur === 'baslangic' ? 'bitis' : 'baslangic';
    if (esit(s.lab[tur], hucre)) return;
    gecmiseEkle();
    const yeni = { ...s.lab, tohum: null };
    if (esit(s.lab[diger], hucre)) yeni[diger] = [...s.lab[tur]]; // ikisi yer değiştirir
    yeni[tur] = [...hucre];
    s.lab = yeni;
    duzenlendi();
  }

  function geriAl() {
    if (kilitli() || !s.gecmis.length) return;
    s.lab = coz(s.gecmis.pop());
    duzenlendi();
  }

  function noktaAl(e) {
    const m = tahta.getScreenCTM();
    if (!m) return null;
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
    return noktadanKenar(p.x / H, p.y / H, N, 0.36);
  }

  function aracSec(arac) {
    s.arac = arac;
    for (const b of document.querySelectorAll('[data-arac]')) b.setAttribute('aria-checked', String(b.dataset.arac === arac));
    onizle(null);
  }

  // ------------------------------------------------------------ koşu

  function dugmeleriGuncelle() {
    const cozulur = enKisaYol(s.lab) !== null;
    const e = s.evre;
    const baslayabilir = cozulur && !s.adimda && ['duzen', 'bitti', 'duraklatildi'].includes(e);
    $('baslat').disabled = !baslayabilir;
    $('baslat').textContent = e === 'duraklatildi' ? 'Sürdür' : 'Başlat';
    $('adim').disabled = !baslayabilir;
    $('duraklat').disabled = !(e === 'kosuyor' || e === 'hazirlaniyor' || s.adimda);
    $('sifirla').disabled = e === 'duzen';
    $('rastgele').disabled = kilitli();
    $('temizle').disabled = kilitli();
    $('geri-al').disabled = kilitli() || !s.gecmis.length;
    for (const r of document.querySelectorAll('input[name=mod]')) r.disabled = kilitli();
    ayarlariGoster(e === 'duzen');
    tahta.classList.toggle('kilitli', kilitli());
    tahta.classList.toggle('ucuyor', e === 'kosuyor' || e === 'hazirlaniyor' || s.adimda);
  }

  function ayarlariGoster(acik) {
    $('ayarlar').hidden = !acik;
    const ozet = $('ayar-ozeti');
    ozet.hidden = acik;
    if (acik) return;
    const a = s.ayar;
    const ad = { llm: 'Dil modeli', kural: 'Kural', tremaux: 'Trémaux' }[s.kosu ? s.kosu.yontem : a.mod];
    const ek = (s.kosu ? s.kosu.yontem : a.mod) === 'llm' ? ` (${a.model}, süre sınırı ${a.sure} sn)` : '';
    ozet.replaceChildren(`${ad}${ek} `, html('span', '', '· değiştirmek için Sıfırla'));
  }

  function kararBaslik(metin, sinif = '', bekliyor = false) {
    const p = $('karar-baslik');
    p.textContent = metin;
    p.className = `karar-baslik ${sinif}${bekliyor ? ' bekliyor' : ''}`;
  }

  function kararTemizle() {
    kararBaslik('Henüz karar yok');
    $('karar-gordugu').textContent = 'Başlat’a bas: drone başlangıç hücresinden bitişi aramaya başlar.';
    $('karar-secenekler').textContent = '—';
    $('karar-neden').textContent = '—';
  }

  function sayilariYaz() {
    const k = s.kosu;
    const mod = k ? k.yontem : s.ayar.mod;
    const parcalar = [['Hamle', k ? k.kayitlar.length : 0, ''], ['Gezilen hücre', `${k ? k.pilot.hafiza.ziyaret.size : 1}/${N * N}`, '']];
    for (const kaynak of SAYAC_SIRASI[mod]) parcalar.push([AD[kaynak], k ? k.sayac[kaynak] : 0, `k-${kaynak}`]);
    $('sayilar').dataset.sutun = String(parcalar.length <= 4 ? parcalar.length : 3);
    $('sayilar').replaceChildren(...parcalar.map(([ad, deger, sinif]) => {
      const d = html('div', `sayi ${sinif}`);
      d.append(html('b', '', String(deger)), html('span', '', ad));
      return d;
    }));
  }

  function gordugunuYaz(kayit) {
    const acik = YONLER.filter((y) => kayit.acik[y]).map((y) => YON_TR[y]);
    const duvar = YONLER.filter((y) => !kayit.acik[y]).map((y) => YON_TR[y]);
    $('karar-gordugu').textContent = `${hucreYazi(kayit.hucre)} hücresi · açık: ${acik.join(', ') || 'yok'} · duvar: ${duvar.join(', ') || 'yok'}`
      + (kayit.bitisGoruldu ? ' · bitiş yanında görünüyor' : '');
  }

  function seceneklerYaz(kayit, secilen) {
    const dd = $('karar-secenekler');
    if (!kayit.sor) {
      dd.textContent = {
        tremaux: 'Trémaux kuralı uygulandı, kimseye sorulmadı.',
        guvenlik: 'Sorulmadı: güvenlik katmanı devrede.',
      }[kayit.kaynak] || 'Sorulmadı: bu hamle kendiliğinden belli.';
      return;
    }
    const liste = html('ul', 'secenek-listesi');
    for (const sc of kayit.durum.secenekler) {
      liste.append(html('li', sc.yon === secilen ? 'secilen' : '', `${YON_TR[sc.yon]}: ${secenekOzeti(sc, 'bitis')}`));
    }
    dd.replaceChildren(liste);
    if (kayit.aciklama.includes('sorulmadı')) dd.append(html('div', 'ipucu', kayit.aciklama));
  }

  function neden(kayit) {
    if (kayit.kaynak === 'llm') return kayit.hedef ? `Model gitmek istediği yeri ${kayit.hedef} diye etiketledi.` : 'Model yönü seçti.';
    if (kayit.kaynak === 'kural') return 'Kural: en yakın keşfedilmemiş yere gidiyor.';
    if (kayit.kaynak === 'yedek') {
      const [sebep] = kayit.gerekce.split(' -> ');
      return `Modelin cevabı kullanılamadı (${sebep}). Bu adımda güvenlik katmanı en yakın keşfedilmemiş yöne gitti.`;
    }
    return kayit.gerekce;
  }

  function baslikMetni(kayit) {
    const y = YON_TR[kayit.yon];
    return {
      llm: `Karar: ${y} · Model (${sayi(kayit.sure)} sn)`,
      kural: `Karar: ${y} · Kural`,
      yedek: `Karar: ${y} · Yedek (güvenlik katmanı)`,
      guvenlik: `Karar: ${y} · Güvenlik katmanı`,
      otomatik: `Karar: ${y} · Otomatik`,
      tremaux: `Karar: ${y} · Trémaux`,
    }[kayit.kaynak];
  }

  function gunlugeEkle(kayit) {
    const li = html('li');
    li.append(html('span', 'no', String(kayit.no)));
    const ana = html('div');
    ana.append(`${hucreYazi(kayit.hucre)} → ${YON_TR[kayit.yon]} · `);
    let etiket = AD[kayit.kaynak];
    if (kayit.kaynak === 'llm') etiket += `, ${sayi(kayit.sure)} sn${kayit.hedef ? `, hedef ${kayit.hedef}` : ''}`;
    ana.append(html('span', `k-${kayit.kaynak}`, etiket));
    if (!kayit.sor || kayit.kaynak === 'yedek') ana.append(` · ${kayit.kaynak === 'yedek' ? kayit.gerekce : kayit.aciklama}`);
    li.append(ana);
    if (kayit.sor && kayit.kaynak !== 'kural') {
      const d = html('details');
      d.append(html('summary', '', 'Modele giden istem ve cevap'));
      d.append(html('pre', '', kayit.istem));
      d.append(html('pre', '', kayit.kaynak === 'llm' ? `Cevap: ${kayit.ham}` : `Cevap kullanılamadı: ${kayit.gerekce}`));
      li.append(d);
    }
    $('gunluk').prepend(li);
  }

  function soruGoster(kayit) {
    gordugunuYaz(kayit);
    seceneklerYaz(kayit, null);
    $('karar-neden').textContent = 'Seçenekler modele soruldu, cevap bekleniyor.';
    const t0 = performance.now();
    const guncelle = () => kararBaslik(`Model düşünüyor… ${sayi((performance.now() - t0) / 1000)} sn`, 'k-llm', true);
    guncelle();
    clearInterval(s.bekleme);
    s.bekleme = setInterval(guncelle, 100);
  }

  function beklemeyiBitir() {
    clearInterval(s.bekleme);
    s.bekleme = null;
  }

  function adimiGoster(kayit) {
    droneKoy(kayit.yeni, kayit.yon, HIZ[s.ayar.hiz] > 0);
    izCiz();
    kararBaslik(baslikMetni(kayit), `k-${kayit.kaynak}`);
    gordugunuYaz(kayit);
    seceneklerYaz(kayit, kayit.yon);
    $('karar-neden').textContent = neden(kayit);
    sayilariYaz();
    gunlugeEkle(kayit);
  }

  function sonucYaz() {
    const k = s.kosu;
    const p = $('sonuc');
    if (k.basari) {
      const en = enKisaYol(k.lab);
      const h = k.kayitlar.length;
      let metin = `Bitişe ${h} hamlede vardı. En kısa yol ${en} hamle${h > en ? `; bu koşu onun ${sayi(h / en, 2)} katı` : ''}.`;
      if (k.yontem === 'llm') {
        const sureler = k.kayitlar.filter((x) => x.kaynak === 'llm').map((x) => x.sure);
        metin += ` Model ${k.sayac.llm} kez karar verdi${sureler.length ? ` (medyan ${sayi(medyan(sureler))} sn)` : ''}; `
          + `${k.sayac.otomatik} hamle otomatik, yedek ${k.sayac.yedek}, güvenlik ${k.sayac.guvenlik}.`;
      }
      p.textContent = metin;
      p.className = 'sonuc iyi';
      kararBaslik('Bitişe vardı', 'k-bitti');
    } else {
      p.textContent = `Bitişe varılamadı: ${k.neden}.`;
      p.className = 'sonuc kotu';
    }
  }

  function kosuyuKur() {
    const a = s.ayar;
    const secenek = { yontem: a.mod, sure: a.sure, soruluyor: soruGoster };
    if (a.mod === 'llm') secenek.cevaplayici = ollamaCevaplayici({ url: a.adres, model: a.model });
    s.kosu = new Kosu(s.lab, secenek);
    $('gunluk').replaceChildren();
    $('sonuc').textContent = '';
    kararTemizle();
    izCiz();
    droneKoy(s.lab.baslangic, null, false);
    sayilariYaz();
  }

  function ollamaDurum(metin, sinif = '') {
    const p = $('ollama-durum');
    p.textContent = metin;
    p.className = `ollama-durum ${sinif}`;
  }

  const modelVar = (modeller, ad) => modeller.some((m) => m === ad || m === `${ad}:latest`);

  // Modelin yüklü olduğunu denetler ve belleğe alır. 'hazir' | 'durduruldu' | 'hata' (nedeni yazılır).
  async function modeliHazirla() {
    const a = s.ayar;
    const anahtar = `${a.adres}|${a.model}`;
    if (s.isitilan === anahtar && Date.now() - s.isitilanZaman < ISITMA_OMRU) return 'hazir';
    s.evre = 'hazirlaniyor';
    dugmeleriGuncelle();
    const denetci = new AbortController();
    s.denetci = denetci;
    const sinir = setTimeout(() => denetci.abort(), 180000);
    kararBaslik('Model hazırlanıyor…', 'k-llm', true);
    $('karar-neden').textContent = 'Model ilk kez belleğe yükleniyor. Bilgisayara göre birkaç saniye ile bir dakika arası sürer.';
    try {
      const modeller = await ollamaModeller({ url: a.adres, sinyal: denetci.signal });
      if (!modelVar(modeller, a.model)) {
        ollamaDurum(`Ollama çalışıyor ama ${a.model} yüklü değil. Terminalde: ollama pull ${a.model}`, 'kotu');
        return 'hata';
      }
      ollamaDurum(`Bağlandı. ${a.model} belleğe yükleniyor…`);
      const sure = await ollamaIsit({ url: a.adres, model: a.model, sinyal: denetci.signal });
      ollamaDurum(`Bağlandı. ${a.model} hazır (hazırlık ${sayi(sure)} sn).`, 'iyi');
      s.isitilan = anahtar;
      s.isitilanZaman = Date.now();
      return 'hazir';
    } catch (e) {
      if (denetci.signal.aborted) {
        ollamaDurum('Model hazırlığı durduruldu ya da 3 dakikada bitmedi.');
        return 'durduruldu';
      }
      ollamaDurum(baglantiAciklamasi(e, location.hostname, a.model), 'kotu');
      return 'hata';
    } finally {
      clearTimeout(sinir);
    }
  }

  async function birAdim() {
    const kosu = s.kosu;
    const denetci = new AbortController();
    s.denetci = denetci;
    s.adimda = true;
    dugmeleriGuncelle();
    let kayit;
    try {
      kayit = await kosu.adimAt(denetci.signal);
    } catch (e) {
      beklemeyiBitir();
      if (!(e instanceof Durduruldu)) throw e;
      if (s.kosu === kosu) kararBaslik('Duraklatıldı: bu soru sürdürünce yeniden sorulur');
      return false;
    } finally {
      s.adimda = false;
    }
    beklemeyiBitir();
    if (s.kosu !== kosu) return false; // bu arada sıfırlandı
    if (kayit) {
      adimiGoster(kayit);
      s.isitilanZaman = Date.now();
    }
    if (kosu.bitti) {
      s.evre = 'bitti';
      izCiz();
      sonucYaz();
    }
    dugmeleriGuncelle();
    return !kosu.bitti;
  }

  async function baslat(tekAdim = false) {
    if (s.evre === 'duzen' || s.evre === 'bitti') {
      kosuyuKur();
      if (s.ayar.mod === 'llm') {
        const kosu = s.kosu;
        const durum = await modeliHazirla();
        if (s.kosu !== kosu) return;
        if (durum !== 'hazir') {
          s.kosu = null;
          s.evre = 'duzen';
          if (durum === 'durduruldu') kararBaslik('Durduruldu');
          else kararBaslik('Başlatılamadı: modele ulaşılamadı', 'k-yedek');
          $('karar-neden').textContent = 'Ayrıntı “Bağlantıyı dene” düğmesinin altında. Kural ya da Trémaux modu modelsiz çalışır.';
          izCiz();
          sayilariYaz();
          dugmeleriGuncelle();
          return;
        }
        kararBaslik('Model hazır', 'k-llm');
      }
    }
    if (tekAdim) {
      s.evre = 'duraklatildi';
      await birAdim();
      dugmeleriGuncelle();
      return;
    }
    s.evre = 'kosuyor';
    dugmeleriGuncelle();
    while (s.evre === 'kosuyor') {
      const devam = await birAdim();
      if (!devam || s.evre !== 'kosuyor') break;
      await uyu(HIZ[s.ayar.hiz]);
    }
    dugmeleriGuncelle();
  }

  function duraklat() {
    if (s.evre === 'kosuyor') s.evre = 'duraklatildi';
    s.denetci?.abort();
    dugmeleriGuncelle();
  }

  function sifirla() {
    s.denetci?.abort();
    beklemeyiBitir();
    s.kosu = null;
    s.evre = 'duzen';
    s.adimda = false;
    $('gunluk').replaceChildren();
    $('sonuc').textContent = '';
    kararTemizle();
    izCiz();
    droneKoy(s.lab.baslangic, null, false);
    sayilariYaz();
    dugmeleriGuncelle();
  }

  // ------------------------------------------------------------ olaylar

  function olaylariBagla() {
    for (const b of document.querySelectorAll('[data-arac]')) b.addEventListener('click', () => aracSec(b.dataset.arac));

    tahta.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      const nokta = noktaAl(e);
      if (!nokta) return;
      if (kilitli()) {
        uyar('Koşu sürerken labirent değiştirilemez. Önce Sıfırla’ya bas.');
        return;
      }
      e.preventDefault();
      if (s.arac === 'duvar') {
        if (!nokta.kenar) return;
        const var_ = !s.lab.duvarlar.has(nokta.kenar);
        gecmiseEkle();
        s.surukle = { var: var_ };
        kenarUygula(nokta.kenar, var_);
        tahta.setPointerCapture(e.pointerId);
      } else {
        noktaKoy(nokta.hucre);
      }
      onizle(null);
    });
    tahta.addEventListener('pointermove', (e) => {
      const nokta = noktaAl(e);
      if (s.surukle) {
        if (nokta?.kenar && s.lab.duvarlar.has(nokta.kenar) !== s.surukle.var) kenarUygula(nokta.kenar, s.surukle.var);
        return;
      }
      onizle(e.pointerType === 'touch' ? null : nokta);
    });
    const birak = () => { s.surukle = null; };
    tahta.addEventListener('pointerup', birak);
    tahta.addEventListener('pointercancel', birak);
    tahta.addEventListener('pointerleave', () => onizle(null));

    tahta.addEventListener('focus', () => imlecCiz(tahta.matches(':focus-visible')));
    tahta.addEventListener('blur', () => imlecCiz(false));
    tahta.addEventListener('keydown', (e) => {
      const yon = { ArrowUp: 'K', ArrowRight: 'D', ArrowDown: 'G', ArrowLeft: 'B' }[e.key];
      if (yon) {
        e.preventDefault();
        if (e.shiftKey) {
          const kenar = kenarAnahtari(s.imlec, yon, N);
          if (!kenar) return;
          if (kilitli()) {
            uyar('Koşu sürerken labirent değiştirilemez. Önce Sıfırla’ya bas.');
            return;
          }
          gecmiseEkle();
          kenarUygula(kenar, !s.lab.duvarlar.has(kenar));
        } else if (icinde(komsu(s.imlec, yon), N)) {
          s.imlec = komsu(s.imlec, yon);
        }
        imlecCiz(true);
      } else if ((e.key === 'Enter' || e.key === ' ') && s.arac !== 'duvar') {
        e.preventDefault();
        if (kilitli()) {
          uyar('Koşu sürerken labirent değiştirilemez. Önce Sıfırla’ya bas.');
          return;
        }
        noktaKoy(s.imlec);
        imlecCiz(true);
      }
    });
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z' && !e.target.closest('input, select, textarea')) {
        e.preventDefault();
        geriAl();
      }
    });

    $('geri-al').addEventListener('click', geriAl);
    $('rastgele').addEventListener('click', () => {
      if (kilitli()) return;
      gecmiseEkle();
      const tohum = 1 + Math.floor(Math.random() * 99999);
      const koru = $('noktalari-koru').checked;
      s.lab = rastgeleLabirent(N, tohum, koru ? { baslangic: s.lab.baslangic, bitis: s.lab.bitis } : {});
      duzenlendi();
    });
    $('temizle').addEventListener('click', () => {
      if (kilitli() || !s.lab.duvarlar.size) return;
      gecmiseEkle();
      s.lab = { ...s.lab, duvarlar: new Set(), tohum: null };
      duzenlendi();
    });
    $('noktalari-koru').addEventListener('change', (e) => {
      s.ayar.koru = e.target.checked;
      kaydet();
    });

    for (const r of document.querySelectorAll('input[name=mod]')) {
      r.addEventListener('change', () => {
        if (!r.checked) return;
        s.ayar.mod = r.value;
        $('ollama-ayar').hidden = r.value !== 'llm';
        if (s.evre === 'bitti') sifirla();
        sayilariYaz();
        kaydet();
      });
    }
    const alan = (id, anahtar, cevir) => $(id).addEventListener('change', () => {
      const deger = cevir($(id).value);
      if (deger === null) {
        $(id).value = s.ayar[anahtar];
        return;
      }
      s.ayar[anahtar] = deger;
      s.isitilan = '';
      kaydet();
    });
    alan('ollama-adres', 'adres', (v) => (/^https?:\/\/\S+$/.test(v.trim()) ? v.trim() : null));
    alan('ollama-model', 'model', (v) => v.trim() || null);
    alan('ollama-sure', 'sure', (v) => (Number(v) >= 2 && Number(v) <= 120 ? Number(v) : null));
    $('hiz').addEventListener('change', (e) => {
      s.ayar.hiz = e.target.value;
      kaydet();
    });

    $('baglanti-dene').addEventListener('click', async () => {
      const a = s.ayar;
      ollamaDurum('Deneniyor…');
      const denetci = new AbortController();
      const sinir = setTimeout(() => denetci.abort(), 6000);
      try {
        const modeller = await ollamaModeller({ url: a.adres, sinyal: denetci.signal });
        if (modelVar(modeller, a.model)) ollamaDurum(`Bağlandı. ${a.model} yüklü; Başlat’a basınca belleğe alınır.`, 'iyi');
        else ollamaDurum(`Bağlandı ama ${a.model} yüklü değil. Terminalde: ollama pull ${a.model}`, 'kotu');
      } catch (e) {
        ollamaDurum(denetci.signal.aborted ? 'Ollama 6 saniyede cevap vermedi. Adres doğru mu?'
          : baglantiAciklamasi(e, location.hostname, a.model), 'kotu');
      } finally {
        clearTimeout(sinir);
      }
    });

    $('baslat').addEventListener('click', () => { baslat(false); });
    $('adim').addEventListener('click', () => { baslat(true); });
    $('duraklat').addEventListener('click', duraklat);
    $('sifirla').addEventListener('click', sifirla);
  }

  function arayuzuKur() {
    tahtaKur();
    s.imlec = [...s.lab.baslangic];
    const a = s.ayar;
    $(`mod-${a.mod}`).checked = true;
    $('ollama-ayar').hidden = a.mod !== 'llm';
    $('ollama-adres').value = a.adres;
    $('ollama-model').value = a.model;
    $('ollama-sure').value = a.sure;
    $('hiz').value = a.hiz;
    $('noktalari-koru').checked = a.koru;
    $('llm-not').textContent = yerel ? '' : 'Bu adreste çalışmaz: siteyi kendi bilgisayarında aç (aşağıda nasıl yapılacağı var).';
    ollamaDurum(yerel ? 'Bağlantı henüz denenmedi.' : 'Bu sayfa localhost’tan açılmadı; dil modeline bağlanamaz.');
    labCiz();
    kararTemizle();
    droneKoy(s.lab.baslangic, null, false);
    sayilariYaz();
    olaylariBagla();
    dugmeleriGuncelle();
  }

  const sicak = window.claude?.hot;
  sicak?.snapshot?.(() => (s.lab ? { lab: kodla(s.lab), ayar: s.ayar } : {}));
  const basla = (veri) => {
    yukle(veri);
    arayuzuKur();
  };
  if (sicak?.ready) sicak.ready(basla);
  else basla(sicak?.data ?? {});
}
