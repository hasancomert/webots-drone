// Drone'un karar kodu, tarayıcı için: controllers/labirent_drone içindeki tremaux.py, guvenlik.py,
// pilot.py, algi.py (durum_olustur) ve karar.py'nin (istem, etiketler, cevap) JavaScript karşılığı.
// Mantık Python'dakiyle aynıdır; tests/test_web.py iki sürümün her labirentte aynı adımları attığını,
// aynı açıklamaları yazdığını ve modele aynı isteği gönderdiğini dener.
//
// Tek fark hedeftir. Webots'ta hedef dış duvardaki çıkıştır (hedef 'cikis'); sitede ızgaranın
// içindeki bitiş hücresidir (hedef 'bitis'). Bitiş, drone'un yanındaki hücreden aradaki taraf
// açıksa görülür ve bundan sonra "dışarısı" gibi sayılır: o yöne gitmek görevi bitirir.
// Drone bitişin yerini bilmez; iç duvarları da bilmez, gezdiği hücrelerde ölçtüğünü bilir.
//
// Hücreler [i, j] dizisidir: i doğuya, j kuzeye doğru artar. Haritalar "i,j" anahtarlı Map'tir.

export const YONLER = ['K', 'D', 'G', 'B']; // Kuzey (+j), Doğu (+i), Güney (-j), Batı (-i)
export const ADIM = { K: [0, 1], D: [1, 0], G: [0, -1], B: [-1, 0] };
export const TERS = { K: 'G', D: 'B', G: 'K', B: 'D' };
export const YON_JSON = { K: 'KUZEY', D: 'DOGU', G: 'GUNEY', B: 'BATI' };
export const JSON_YON = { KUZEY: 'K', DOGU: 'D', GUNEY: 'G', BATI: 'B' };
export const YON_TR = { K: 'KUZEY', D: 'DOĞU', G: 'GÜNEY', B: 'BATI' };
export const DONGU_BOYLARI = [2, 4, 6]; // döngü korumasının yakaladığı kapalı yol uzunlukları (hamle)
export const MODLAR = ['llm', 'klasik'];

export const komsu = (c, y) => [c[0] + ADIM[y][0], c[1] + ADIM[y][1]];
export const icinde = (c, n) => c[0] >= 0 && c[0] < n && c[1] >= 0 && c[1] < n;
export const anahtar = (c) => `${c[0]},${c[1]}`;

// Labirentin içi: ızgaradaki ve bitiş olmayan hücre. bitis: görülen bitişin anahtarı ya da null.
const icMi = (c, n, bitis) => icinde(c, n) && anahtar(c) !== bitis;

// Hedefe göre değişen sözcükler. 'cikis' Python sürümüyle harfi harfine aynıdır.
const METIN = {
  cikis: {
    etiket: 'ÇIKIŞ', amac: 've dış duvardaki tek ÇIKIŞI arıyorsun.', hedefe: 'çıkışa', anlam: 'o taraf labirentin dışı',
    bilinen: 'bilinen çıkış', bilinene: 'bilinen çıkışa', bas: 'Çıkış', secenek: 'bu taraf labirentin dışına açılıyor', ozet: 'bu yön ÇIKIŞ',
    goruldu: 'Çıkış görüldü: dışarı çıkıyor', gorunuyor: 'Çıkış görünüyor', ad: 'çıkış',
  },
  bitis: {
    etiket: 'BİTİŞ', amac: 've tek BİTİŞ hücresini arıyorsun.', hedefe: 'bitişe', anlam: 'o taraf bitiş hücresi',
    bilinen: 'bilinen bitiş', bilinene: 'bilinen bitişe', bas: 'Bitiş', secenek: 'bu taraf bitiş hücresine açılıyor', ozet: 'bu yön BİTİŞ',
    goruldu: 'Bitiş görüldü: bitişe gidiyor', gorunuyor: 'Bitiş görünüyor', ad: 'bitiş',
  },
};

export const etiketler = (hedef = 'cikis') => [METIN[hedef].etiket, 'YENİ', 'GEZİLDİ', 'GEREKSİZ'];

export class LLMHatasi extends Error {
  constructor(mesaj) {
    super(mesaj);
    this.name = 'LLMHatasi';
  }
}

// ---------------------------------------------------------------- güvenlik katmanı (guvenlik.py)

// acik: Map("i,j" -> {K, D, G, B}) gezilmiş hücreler. Bilinen çıkışa (bitişe), yoksa en yakın
// keşfedilmemiş kapıya giden yolun ilk yönü (BFS).
export function kesifYonu(acik, hucre, n, bitis = null, hedef = 'cikis') {
  const ilk = new Map([[anahtar(hucre), null]]); // hücre -> oraya giden yolun ilk adımı
  const sira = [hucre]; // BFS sırası: yakın hücreler önce
  for (let s = 0; s < sira.length; s++) {
    const c = sira[s];
    const ac = acik.get(anahtar(c));
    for (const y of YONLER) {
      const nb = komsu(c, y);
      const k = anahtar(nb);
      if (ac[y] && icMi(nb, n, bitis) && acik.has(k) && !ilk.has(k)) {
        ilk.set(k, ilk.get(anahtar(c)) || y);
        sira.push(nb);
      }
    }
  }
  const kapilar = (c, cikis) => YONLER.filter((y) => {
    const nb = komsu(c, y);
    if (!acik.get(anahtar(c))[y]) return false;
    return cikis ? !icMi(nb, n, bitis) : icMi(nb, n, bitis) && !acik.has(anahtar(nb));
  });
  for (const cikis of [true, false]) {
    for (const c of sira) {
      const k = kapilar(c, cikis);
      if (k.length) return ilk.get(anahtar(c)) || k[0];
    }
  }
  throw new Error(`keşfedilecek kapı kalmadı: ${METIN[hedef].hedefe} yol yok`);
}

// Model bilinen bir yönü seçince sormadan gidilecek yol: ilki hep `yon`. Bulunulan hücreye
// dönmeden, bilinen geçitlerden en yakın keşif noktasına (keşfedilmemiş ya da dışarı açılan kapısı
// olan bilinen hücre) gider. Komşu bilinmiyorsa ya da o yolda gidilecek yer yoksa [yon].
export function yonRotasi(acik, hucre, yon, n, bitis = null) {
  const ilk = komsu(hucre, yon);
  if (!icMi(ilk, n, bitis) || !acik.has(anahtar(ilk))) return [yon];
  const hk = anahtar(hucre);
  const onceki = new Map([[anahtar(ilk), null]]); // hücre -> [önceki hücre, oradan gelinen yön]
  const kuyruk = [ilk];
  for (let s = 0; s < kuyruk.length; s++) {
    let c = kuyruk[s];
    const ac = acik.get(anahtar(c));
    const kapi = YONLER.some((y) => ac[y] && (!icMi(komsu(c, y), n, bitis) || !acik.has(anahtar(komsu(c, y)))));
    if (kapi) {
      const yol = [];
      for (let p = onceki.get(anahtar(c)); p !== null; p = onceki.get(anahtar(c))) {
        [c] = p;
        yol.push(p[1]);
      }
      return [yon, ...yol.reverse()];
    }
    for (const y of YONLER) {
      const nb = komsu(c, y);
      const k = anahtar(nb);
      if (ac[y] && k !== hk && !onceki.has(k)) {
        onceki.set(k, [c, y]);
        kuyruk.push(nb);
      }
    }
  }
  return [yon];
}

// `yon`a çıkınca, bu hücreye dönmeden, keşfedilmemiş bir hücreye ve bilinen çıkışa (bitişe) en az
// kaç hamle var (yoksa null). İkisi de null ise o kol tamamen gezilmiştir (GEREKSİZ).
export function yonBilgisi(acik, hucre, yon, n, bitis = null) {
  const sonuc = { kesif: null, cikis: null };
  const ilk = komsu(hucre, yon);
  if (!icMi(ilk, n, bitis)) {
    sonuc.cikis = 1;
    return sonuc;
  }
  if (!acik.has(anahtar(ilk))) {
    sonuc.kesif = 1;
    return sonuc;
  }
  const hk = anahtar(hucre);
  const uzaklik = new Map([[anahtar(ilk), 1]]);
  const kuyruk = [ilk];
  for (let s = 0; s < kuyruk.length; s++) {
    const c = kuyruk[s];
    const ac = acik.get(anahtar(c));
    const d = uzaklik.get(anahtar(c)) + 1;
    for (const y of YONLER) {
      if (!ac[y]) continue;
      const nb = komsu(c, y);
      const k = anahtar(nb);
      if (!icMi(nb, n, bitis)) sonuc.cikis = sonuc.cikis || d;
      else if (!acik.has(k)) sonuc.kesif = sonuc.kesif || d;
      else if (k !== hk && !uzaklik.has(k)) {
        uzaklik.set(k, d);
        kuyruk.push(nb);
      }
    }
  }
  return sonuc;
}

export function gereksizMi(acik, hucre, yon, n, bitis = null) {
  const b = yonBilgisi(acik, hucre, yon, n, bitis);
  return b.kesif === null && b.cikis === null;
}

// Tamamen gezilmiş kola açılmayan yönler, sırası korunarak. Hepsi gezilmişse hepsi.
export function yararliYonler(acik, hucre, yonler, n, bitis = null) {
  const kalan = yonler.filter((y) => !gereksizMi(acik, hucre, y, n, bitis));
  return kalan.length ? kalan : [...yonler];
}

// ---------------------------------------------------------------- hafıza ve Trémaux (tremaux.py)

export class Tremaux {
  constructor(n, baslangic, hedef = 'cikis') {
    this.n = n;
    this.hedef = hedef;
    this.hucre = [...baslangic];
    this.gelinen = null; // az önce geçilen giriş (bulunulan hücreden bakışla)
    this.isaret = new Map(); // "i,j>Y" -> işaret sayısı
    this.gecis = new Map(); // geçit -> kaç kez geçildi
    this.ziyaret = new Map([[anahtar(baslangic), 1]]);
    this.acik = new Map(); // "i,j" -> {yön: açık mı}
    this.hamleler = [];
    this.bitti = false;
    this.bitis = null; // görülen bitiş hücresinin anahtarı
    this._son = null;
  }

  ic(c) {
    return icMi(c, this.n, this.bitis);
  }

  gozlem(acik, bitis = null) {
    this.acik.set(anahtar(this.hucre), { ...acik });
    if (bitis) this.bitis = anahtar(bitis);
  }

  _isaret(hucre, yon) {
    return this.isaret.get(`${anahtar(hucre)}>${yon}`) || 0;
  }

  _gecit(hucre, yon) {
    const nb = komsu(hucre, yon);
    return icinde(nb, this.n) ? [anahtar(hucre), anahtar(nb)].sort().join('|') : `${anahtar(hucre)}>${yon}`;
  }

  gecisSayisi(hucre, yon) {
    return this.gecis.get(this._gecit(hucre, yon)) || 0;
  }

  _sonuc(tur, izinli, kural) {
    this._son = { tur, izinli, kural };
    return this._son;
  }

  secenekler() {
    if (this.bitti) throw new Error('drone zaten çıktı');
    if (!this.acik.has(anahtar(this.hucre))) throw new Error('önce gozlem() çağrılmalı');
    const ac = this.acik.get(anahtar(this.hucre));
    const girisler = YONLER.filter((y) => ac[y]);
    if (!girisler.length) throw new Error('hücrenin hiç açık tarafı yok');
    const cikislar = girisler.filter((y) => !this.ic(komsu(this.hucre, y)));
    if (cikislar.length) return this._sonuc('cikis', cikislar.slice(0, 1), METIN[this.hedef].gorunuyor);
    const isaret = Object.fromEntries(girisler.map((y) => [y, this._isaret(this.hucre, y)]));
    const baskaIsaretli = girisler.some((y) => y !== this.gelinen && isaret[y] > 0);
    if (!baskaIsaretli) {
      const isaretsiz = girisler.filter((y) => isaret[y] === 0);
      if (isaretsiz.length) {
        const tur = isaretsiz.length > 1 ? 'secim' : 'zorunlu';
        return this._sonuc(tur, isaretsiz, tur === 'secim' ? 'Kavşak: keşfedilmemiş yollar' : 'Tek yol');
      }
    }
    if (baskaIsaretli && this.gelinen !== null && isaret[this.gelinen] < 2) {
      return this._sonuc('zorunlu', [this.gelinen], 'Döngü kapandı: geldiği yoldan geri dön');
    }
    const enAz = Math.min(...Object.values(isaret));
    if (enAz >= 2) throw new Error(`bütün girişler iki kez geçildi: ${METIN[this.hedef].hedefe} yol yok`);
    const izinli = girisler.filter((y) => isaret[y] === enAz);
    if (girisler.length === 1) return this._sonuc('zorunlu', izinli, 'Çıkmaz: geri dön');
    return this._sonuc(izinli.length > 1 ? 'secim' : 'zorunlu', izinli, 'En az geçilen yol');
  }

  // serbest=true: yönü Trémaux değil model seçti; yalnız o tarafın açık olması aranır.
  ilerle(yon, serbest = false) {
    if (serbest) {
      if (!(this.acik.get(anahtar(this.hucre)) || {})[yon]) throw new Error(`${yon} yönünde duvar var`);
    } else if (this._son === null || !this._son.izinli.includes(yon)) {
      throw new Error(`${yon} yönü şu an izinli değil`);
    }
    const eski = this.hucre;
    const ik = `${anahtar(eski)}>${yon}`;
    this.isaret.set(ik, (this.isaret.get(ik) || 0) + 1);
    const g = this._gecit(eski, yon);
    this.gecis.set(g, (this.gecis.get(g) || 0) + 1);
    this.hamleler.push(yon);
    this._son = null;
    const yeni = komsu(eski, yon);
    this.hucre = yeni;
    if (!this.ic(yeni)) {
      this.bitti = true;
      return;
    }
    const tk = `${anahtar(yeni)}>${TERS[yon]}`;
    this.isaret.set(tk, (this.isaret.get(tk) || 0) + 1);
    this.gelinen = TERS[yon];
    this.ziyaret.set(anahtar(yeni), (this.ziyaret.get(anahtar(yeni)) || 0) + 1);
  }
}

// ---------------------------------------------------------------- pilot (pilot.py)

// mod 'llm': kararı model verir (sitede model ya da kural); otomatik hamleler ve güvenlik katmanı
// Python'daki gibidir. mod 'klasik': kararları Trémaux verir.
export class Pilot {
  constructor(n, baslangic, mod, { butce = null, yolTakibi = true, gereksiziEle = true, hedef = 'cikis' } = {}) {
    if (!MODLAR.includes(mod)) throw new Error(`mod ${MODLAR.join(', ')} içinden olmalı: ${mod}`);
    this.n = n;
    this.mod = mod;
    this.hedef = hedef;
    this.hafiza = new Tremaux(n, baslangic, hedef);
    this.butce = butce === null ? 2 * n * n : butce;
    this.yolTakibi = yolTakibi;
    this.gereksiziEle = gereksiziEle;
    this.guvenlikModu = false;
    this.rota = []; // modelin seçtiği keşif noktasına kalan hamleler
    this.son = null;
  }

  get tamYetki() {
    return this.mod === 'llm';
  }

  _kesif() {
    const h = this.hafiza;
    return kesifYonu(h.acik, h.hucre, this.n, h.bitis, this.hedef);
  }

  // Hücrede ölçülen açık taraflarla ({K, D, G, B}) bir sonraki adım. bitis: görülen bitiş hücresi.
  adim(acik, bitis = null) {
    const h = this.hafiza;
    h.gozlem(acik, bitis);
    if (this.tamYetki) {
      const yonler = YONLER.filter((y) => acik[y]);
      if (!yonler.length) throw new Error('hücrenin hiç açık tarafı yok');
      if (this.rota.length && !acik[this.rota[0]]) this.rota = []; // ölçüm haritayla uyuşmadı
      const cikis = yonler.filter((y) => !h.ic(komsu(h.hucre, y)));
      let yararli;
      let boy;
      if (cikis.length && this.yolTakibi) {
        this.rota = [];
        this.son = adimYap(false, cikis.slice(0, 1), 'otomatik', METIN[this.hedef].goruldu);
      } else if (this.guvenlikModu || h.hamleler.length >= this.butce) {
        this.guvenlikModu = true;
        this.son = adimYap(false, [this._kesif()], 'guvenlik',
          `Güvenlik: ${this.butce} hamlelik bütçe doldu, en yakın keşfedilmemiş yöne`);
      } else if (this.rota.length) {
        this.son = adimYap(false, [this.rota.shift()], 'otomatik', 'Seçilen keşfedilmemiş yere gidiyor');
      } else if (yonler.length === 1) {
        this.son = adimYap(false, yonler, 'otomatik', 'Çıkmaz: tek açık yön');
      } else if ((yararli = this._yararli(yonler)).length === 1) {
        this.son = adimYap(false, yararli, 'otomatik',
          `Öbür yönler tamamen gezildi, ${METIN[this.hedef].ad} orada olamaz: tek yön kaldı`);
      } else if ((boy = this._dongu())) {
        const neden = boy === 2 ? 'iki hücre arasında gidip geliyor' : `aynı ${boy} hamlelik döngüyü tekrarlıyor`;
        this.son = adimYap(false, [this._kesif()], 'guvenlik', `Güvenlik: ${neden}, en yakın keşfedilmemiş yöne`);
      } else {
        const elenen = yonler.filter((y) => !yararli.includes(y)).map((y) => YON_TR[y]);
        this.son = adimYap(true, yararli, '', elenen.length ? `${elenen.join(', ')} tamamen gezildi, sorulmadı`
          : 'bütün açık yönler');
      }
      return this.son;
    }
    const s = h.secenekler();
    if (s.tur !== 'secim') this.son = adimYap(false, s.izinli.slice(0, 1), 'otomatik', s.kural);
    else this.son = adimYap(false, s.izinli.slice(0, 1), 'tremaux', 'Trémaux: ilk izinli yön (K, D, G, B sırası)');
    return this.son;
  }

  _yararli(yonler) {
    if (!this.gereksiziEle) return yonler;
    const h = this.hafiza;
    return yararliYonler(h.acik, h.hucre, yonler, this.n, h.bitis);
  }

  // Son hamleler aynı kapalı yolu üst üste iki kez mi tekrarlıyor? Yolun boyu ya da null.
  _dongu() {
    const h = this.hafiza.hamleler;
    for (const boy of DONGU_BOYLARI) {
      if (h.length < 2 * boy) continue;
      const son = h.slice(-boy);
      const once = h.slice(-2 * boy, -boy);
      const say = (x) => son.filter((y) => y === x).length;
      if (once.join('') === son.join('') && say('K') === say('G') && say('D') === say('B')) return boy;
    }
    return null;
  }

  // Modelin cevabı kullanılamadığında gidilecek yön ve açıklaması.
  yedek() {
    if (this.tamYetki) return [this._kesif(), 'Güvenlik: en yakın keşfedilmemiş yön'];
    return [this.son.yonler[0], "Trémaux'nun ilk izinli yönü"];
  }

  durum() {
    return durumOlustur(this.hafiza, this.son.yonler, this.n);
  }

  ilerle(yon) {
    const h = this.hafiza;
    if (this.yolTakibi && this.tamYetki && this.son !== null && this.son.sor) {
      this.rota = yonRotasi(h.acik, h.hucre, yon, this.n, h.bitis).slice(1);
    }
    h.ilerle(yon, this.tamYetki);
    this.son = null;
  }
}

function adimYap(sor, yonler, kaynak, aciklama) {
  return { sor, yonler: [...yonler], kaynak, aciklama };
}

// ---------------------------------------------------------------- istem (algi.py, karar.py)

// Modele giden durum: sorulan seçenekler ve onlar hakkında haritadan bilinenler.
export function durumOlustur(t, izinli, n) {
  const hucre = t.hucre;
  return {
    n,
    hucre: [...hucre],
    ziyaret_sayisi: t.ziyaret.size,
    secenekler: izinli.map((y) => {
      const b = yonBilgisi(t.acik, hucre, y, n, t.bitis);
      return {
        yon: y,
        komsu_ziyaret: t.ziyaret.get(anahtar(komsu(hucre, y))) || 0,
        cikis: !t.ic(komsu(hucre, y)),
        gecis: t.gecisSayisi(hucre, y),
        geldigi: y === t.gelinen,
        kesif: b.kesif,
        bilinen_cikis: b.cikis,
      };
    }),
    son_hamleler: t.hamleler.slice(-4),
  };
}

export function sistemMesaji(n, hedef = 'cikis') {
  const m = METIN[hedef];
  return `Sen bir keşif drone'unun karar birimisin. ${n}x${n} hücrelik bir labirentin içindesin ${m.amac} `
    + 'İç duvarların yerini bilmiyorsun; gezdiğin hücrelerden bir harita çıkarıyorsun. Her hücrede gidebileceğin '
    + 'yönler etiketli verilir (duvarlar listede yoktur); hangisine gideceğine sen karar verirsin. '
    + `Amacın ${m.hedefe} olabildiğince az hamleyle ulaşmak.\n`
    + `Etiketler: ${m.etiket} = ${m.anlam}. YENİ = hiç gidilmemiş hücre. GEZİLDİ = daha önce gidildi ama o yolun `
    + `ötesinde keşfedilmemiş yer ya da ${m.bilinen} var. GEREKSİZ = o taraf tamamen gezildi, orada keşfedilecek `
    + 'yer kalmadı.\n'
    + `${m.bas} yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir.\n`
    + 'Cevabını yalnız JSON olarak ver: {"hedef": "...", "yon": "..."}. Önce "hedef"e gitmek istediğin yerin '
    + `etiketini (${m.etiket}, YENİ, GEZİLDİ ya da GEREKSİZ), sonra "yon"a o etiketli seçeneğin yönünü yaz.`;
}

export function etiket(s, hedef = 'cikis') {
  if (s.cikis) return METIN[hedef].etiket;
  if (s.komsu_ziyaret === 0) return 'YENİ';
  if (s.kesif == null && s.bilinen_cikis == null) return 'GEREKSİZ';
  return 'GEZİLDİ';
}

// Hücredeki seçeneklerin etiketleri, etiketler() sırasıyla; durum yoksa null.
export function hucreEtiketleri(durum, hedef = 'cikis') {
  if (!durum) return null;
  const var_ = new Set(durum.secenekler.map((s) => etiket(s, hedef)));
  return etiketler(hedef).filter((e) => var_.has(e));
}

export function secenekBilgisi(s, hedef = 'cikis') {
  const m = METIN[hedef];
  const e = etiket(s, hedef);
  if (e === m.etiket) return `${m.etiket}: ${m.secenek}`;
  if (e === 'YENİ') return 'YENİ: hiç gidilmemiş hücre';
  const parca = [`${e}${s.geldigi ? ' (geldiğin yön)' : ''}: ${s.komsu_ziyaret} kez gidildi`];
  if (e === 'GEREKSİZ') parca.push('o tarafta keşfedilmemiş yer kalmadı');
  else if (s.kesif != null) parca.push(`o yoldan ${s.kesif} hamlede keşfedilmemiş bir yere varılır`);
  if (s.bilinen_cikis != null) parca.push(`o yoldan ${m.bilinene} ${s.bilinen_cikis} hamle`);
  return parca.join(', ');
}

// Aynı bilginin ekrana sığan kısa hâli.
export function secenekOzeti(s, hedef = 'cikis') {
  const m = METIN[hedef];
  const e = etiket(s, hedef);
  if (e === m.etiket) return m.ozet;
  if (e === 'YENİ') return 'YENİ · hiç gidilmedi';
  const parca = [e, `${s.komsu_ziyaret} kez gidildi${s.geldigi ? ' (geldiği yön)' : ''}`];
  if (e === 'GEREKSİZ') parca.push('keşfedilecek yer yok');
  else if (s.kesif != null) parca.push(`yeni yere ${s.kesif} hamle`);
  if (s.bilinen_cikis != null) parca.push(`${m.hedefe} ${s.bilinen_cikis} hamle`);
  return parca.join(' · ');
}

export function kullaniciMesaji(durum, hedef = 'cikis') {
  const n = durum.n;
  const satirlar = [
    `Konum: hücre (${durum.hucre[0]},${durum.hucre[1]}), labirent ${n}x${n}. `
      + `Ziyaret edilen hücre: ${durum.ziyaret_sayisi}/${n * n}.`,
    'Seçenekler:',
  ];
  for (const s of durum.secenekler) satirlar.push(`- ${YON_JSON[s.yon]}: ${secenekBilgisi(s, hedef)}`);
  satirlar.push('Hangi yönü seçiyorsun?');
  return satirlar.join('\n');
}

// Ollama /api/chat isteği. Şema: hedef bu hücredeki etiketlerden, yön sorulan seçeneklerden biri.
// Sıcaklık 0 ve sabit seed: aynı durumda aynı cevap.
export function istekGovdesi(model, sistem, kullanici, izinli, etk = null, hedef = 'cikis') {
  return {
    model,
    messages: [{ role: 'system', content: sistem }, { role: 'user', content: kullanici }],
    stream: false,
    format: {
      type: 'object',
      properties: {
        hedef: { type: 'string', enum: [...(etk && etk.length ? etk : etiketler(hedef))] },
        yon: { type: 'string', enum: izinli.map((y) => YON_JSON[y]) },
      },
      required: ['hedef', 'yon'],
    },
    options: { temperature: 0, num_predict: 80, seed: 0 },
    keep_alive: '30m',
  };
}

function jsonAyikla(metin) {
  const temiz = metin.replace(/<think>[\s\S]*?<\/think>/g, '').trim();
  try {
    return JSON.parse(temiz);
  } catch { /* metnin içindeki nesne denenir */ }
  const bas = temiz.indexOf('{');
  const son = temiz.lastIndexOf('}');
  if (bas !== -1 && son > bas) {
    try {
      return JSON.parse(temiz.slice(bas, son + 1));
    } catch { /* JSON değil */ }
  }
  throw new LLMHatasi('cevap JSON değil');
}

// Modelin cevabından yön (sorulan seçeneklerden biri olmalı) ve yazdığı hedef etiketi.
export function cevabiCoz(metin, izinli) {
  const veri = jsonAyikla(metin);
  if (veri === null || typeof veri !== 'object' || Array.isArray(veri)) throw new LLMHatasi('cevap JSON nesnesi değil');
  const ad = String(veri.yon ?? '').trim().toUpperCase();
  const yon = Object.hasOwn(JSON_YON, ad) ? JSON_YON[ad] : undefined;
  if (!izinli.includes(yon)) throw new LLMHatasi(`izinsiz yön: ${JSON.stringify(veri.yon ?? null)}`);
  return { yon, hedef: typeof veri.hedef === 'string' ? veri.hedef : '', ham: metin };
}
