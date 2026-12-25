// Bir koşu: Pilot + sitenin labirenti + kararı veren (LLM, kural ya da Trémaux). Python'daki
// tools/degerlendir_2b.py döngüsünün karşılığı. Sitedeki animasyon ve web/arac/olc.mjs bunu kullanır.
//
// Yöntemler:
//   llm      soruları modele sorar (cevaplayici: async (istek, sinyal) => {yon, hedef, ham, sure});
//            cevap gelmezse, geçersizse ya da süre sınırı dolarsa o adımda güvenlik katmanı seçer (yedek)
//   kural    soruları güvenlik katmanının kuralı cevaplar: en yakın keşfedilmemiş yer (LLM yok)
//   tremaux  kararları Trémaux verir (klasik algoritma)
// Otomatik hamleler (çıkmaz, tek yön, bitiş görüldü, seçilen yere yol) üç yöntemde de aynıdır.
import { LLMHatasi, Pilot, hucreEtiketleri, kullaniciMesaji, sistemMesaji } from './cekirdek.js';
import { esit, gozlem } from './labirent.js';

export const KAYNAKLAR = ['llm', 'kural', 'yedek', 'otomatik', 'guvenlik', 'tremaux'];

export class Durduruldu extends Error {
  constructor() {
    super('durduruldu');
    this.name = 'Durduruldu';
  }
}

const sayi = (x) => String(x).replace('.', ',');

export class Kosu {
  // soruluyor(kayit): modele sormadan hemen önce çağrılır (arayüz soruyu ve bekleme süresini gösterir).
  constructor(lab, {
    yontem = 'kural', cevaplayici = null, sure = 10, butce = null, hamleSiniri = null, soruluyor = null,
  } = {}) {
    if (!['llm', 'kural', 'tremaux'].includes(yontem)) throw new Error(`bilinmeyen yöntem: ${yontem}`);
    if (yontem === 'llm' && typeof cevaplayici !== 'function') throw new Error('llm yöntemi cevaplayıcı ister');
    this.lab = lab;
    this.yontem = yontem;
    this.cevaplayici = cevaplayici;
    this.sure = sure;
    this.soruluyor = soruluyor;
    this.pilot = new Pilot(lab.n, lab.baslangic, yontem === 'tremaux' ? 'klasik' : 'llm', { butce, hedef: 'bitis' });
    this.sistem = sistemMesaji(lab.n, 'bitis');
    this.hamleSiniri = hamleSiniri ?? 20 * lab.n * lab.n;
    this.sayac = Object.fromEntries(KAYNAKLAR.map((k) => [k, 0]));
    this.kayitlar = [];
    this.bitti = false;
    this.basari = false;
    this.neden = '';
  }

  get hucre() {
    return [...this.pilot.hafiza.hucre];
  }

  _bitir(basari, neden) {
    this.bitti = true;
    this.basari = basari;
    this.neden = neden;
  }

  // Bir hamle atar ve kaydını döndürür; koşu bittiyse null. Kullanıcı sinyalle durdurursa
  // Durduruldu fırlatır ve hamle atılmaz (aynı soru sonra yeniden sorulabilir).
  async adimAt(sinyal = null) {
    if (this.bitti) return null;
    const p = this.pilot;
    const h = p.hafiza;
    if (h.hamleler.length >= this.hamleSiniri) {
      this._bitir(false, 'hamle sınırı doldu');
      return null;
    }
    const hucre = [...h.hucre];
    const g = gozlem(this.lab, hucre);
    let adim;
    try {
      adim = p.adim(g.acik, g.bitis);
    } catch (e) {
      this._bitir(false, e.message);
      return null;
    }
    const kayit = {
      no: this.kayitlar.length + 1, hucre, acik: g.acik, bitisGoruldu: g.bitis !== null,
      sor: adim.sor, secenekler: [...adim.yonler], aciklama: adim.aciklama,
    };
    let kaynak;
    let yon;
    let gerekce;
    if (adim.sor) {
      const durum = p.durum();
      kayit.durum = durum;
      kayit.istem = kullaniciMesaji(durum, 'bitis');
      if (this.yontem === 'kural') {
        try {
          [yon] = p.yedek();
        } catch (e) {
          this._bitir(false, e.message);
          return null;
        }
        kaynak = 'kural';
        gerekce = 'Kural: en yakın keşfedilmemiş yere';
      } else {
        const istek = {
          sistem: this.sistem, kullanici: kayit.istem, izinli: [...adim.yonler],
          etiketler: hucreEtiketleri(durum, 'bitis'), durum,
        };
        this.soruluyor?.(kayit);
        const t0 = performance.now();
        try {
          const c = await this._sor(istek, sinyal);
          yon = c.yon;
          kaynak = 'llm';
          gerekce = c.gerekce || '';
          Object.assign(kayit, { hedef: c.hedef || '', ham: c.ham || '', sayac: c.sayac || null });
          kayit.sure = c.sure ?? (performance.now() - t0) / 1000;
        } catch (e) {
          if (e instanceof Durduruldu) throw e;
          let aciklama;
          try {
            [yon, aciklama] = p.yedek();
          } catch (e2) {
            this._bitir(false, e2.message);
            return null;
          }
          kaynak = 'yedek';
          gerekce = `${e.message} -> ${aciklama}`;
          kayit.sure = (performance.now() - t0) / 1000;
        }
      }
    } else {
      kaynak = adim.kaynak;
      [yon] = adim.yonler;
      gerekce = adim.aciklama;
    }
    Object.assign(kayit, { kaynak, yon, gerekce });
    this.sayac[kaynak] += 1;
    p.ilerle(yon);
    kayit.yeni = [...h.hucre];
    this.kayitlar.push(kayit);
    if (h.bitti || esit(h.hucre, this.lab.bitis)) this._bitir(true, 'bitişe vardı');
    return kayit;
  }

  // Modele sorar: süre sınırı, kullanıcının durdurması ve cevabın sorulan yönlerden biri olması.
  async _sor(istek, sinyal) {
    if (sinyal?.aborted) throw new Durduruldu();
    const denetci = new AbortController(); // cevaplayıcının isteğini (fetch) iptal eder
    let zamanlayici;
    let durdur;
    const sureDoldu = new Promise((_, ret) => {
      zamanlayici = setTimeout(() => {
        ret(new LLMHatasi(`${sayi(this.sure)} sn içinde cevap gelmedi`)); // önce sonuç, sonra iptal
        denetci.abort();
      }, this.sure * 1000);
    });
    const durduruldu = new Promise((_, ret) => {
      durdur = () => {
        ret(new Durduruldu());
        denetci.abort();
      };
      sinyal?.addEventListener('abort', durdur, { once: true });
    });
    durduruldu.catch(() => {});
    try {
      const c = await Promise.race([Promise.resolve().then(() => this.cevaplayici(istek, denetci.signal)), sureDoldu, durduruldu]);
      if (!c || !istek.izinli.includes(c.yon)) throw new LLMHatasi('LLM izinsiz yön seçti');
      return c;
    } catch (e) {
      if (sinyal?.aborted) throw new Durduruldu();
      if (e?.name === 'AbortError') throw new LLMHatasi(`${sayi(this.sure)} sn içinde cevap gelmedi`);
      throw e;
    } finally {
      clearTimeout(zamanlayici);
      sinyal?.removeEventListener('abort', durdur);
    }
  }
}
