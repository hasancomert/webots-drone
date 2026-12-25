// tests/test_web.py için: verilen labirentleri JavaScript'teki Pilot ile çözer, her adımı JSON yazar.
// Girdi (stdin): {"durumlar": [{n, baslangic, acik: {"i,j": {K, D, G, B}}, mod, secici, hamle_siniri}]}
// Çıktı (stdout): her durum için {adimlar, bitti, hata}. Python'daki python_izi() ile aynı biçim.
import { readFileSync } from 'node:fs';
import {
  Pilot, anahtar, hucreEtiketleri, istekGovdesi, kullaniciMesaji, sistemMesaji,
} from '../cekirdek.js';

function secim(secici, pilot, adim, k) {
  const yonler = adim.yonler;
  if (secici === 'ilk') return yonler[0];
  if (secici === 'son') return yonler[yonler.length - 1];
  if (secici === 'sirali') return yonler[(7 * k + 3) % yonler.length];
  if (secici === 'kural') return pilot.yedek()[0];
  if (secici === 'geri') {
    const gelinen = pilot.hafiza.gelinen;
    return yonler.includes(gelinen) ? gelinen : yonler[yonler.length - 1];
  }
  throw new Error(`bilinmeyen seçici: ${secici}`);
}

function iz(d) {
  const acik = new Map(Object.entries(d.acik));
  const pilot = new Pilot(d.n, d.baslangic, d.mod);
  const sistem = sistemMesaji(d.n);
  const adimlar = [];
  let k = 0;
  let hata = null;
  for (let s = 0; s < d.hamle_siniri; s++) {
    const hucre = pilot.hafiza.hucre;
    let adim;
    try {
      adim = pilot.adim(acik.get(anahtar(hucre)));
    } catch (e) {
      hata = e.message;
      break;
    }
    const kayit = {
      hucre: [...hucre], sor: adim.sor, yonler: [...adim.yonler], kaynak: adim.kaynak, aciklama: adim.aciklama,
    };
    let yon;
    if (adim.sor) {
      const durum = pilot.durum();
      kayit.govde = istekGovdesi('m', sistem, kullaniciMesaji(durum), adim.yonler, hucreEtiketleri(durum));
      yon = secim(d.secici, pilot, adim, k);
      k += 1;
    } else {
      yon = adim.yonler[0];
    }
    kayit.yon = yon;
    adimlar.push(kayit);
    pilot.ilerle(yon);
    if (pilot.hafiza.bitti) break;
  }
  return { adimlar, bitti: pilot.hafiza.bitti, hata };
}

const girdi = JSON.parse(readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(girdi.durumlar.map(iz)));
