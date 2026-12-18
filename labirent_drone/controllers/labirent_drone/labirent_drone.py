"""Labirent drone controller'ı (Webots R2023b, Crazyflie, Python).

Akış: KALKIS -> ALGILA -> (seçim varsa DUSUN) -> HAREKET -> ALGILA ... -> çıkış -> INIS -> BITTI

- Drone iç duvarları bilmez. Her hücre merkezinde 4 mesafe sensörünün birkaç
  adımlık ortalamasıyla açık tarafları ölçer; konumunu GPS'ten bilir.
- Hangi yöne gidileceğini pilot.Pilot belirler. llm modunda birden fazla açık
  yön varsa hepsi LLM'e sorulur. Cevap geçersizse ya da süre sınırında
  gelmezse güvenlik katmanı seçer ve ekranda "YEDEK" yazar. Modlar pilot.py'de.
- Uçuş: Bitcraze'in hız PID'i (pid_controller.py, MIT) ve hücre merkezine
  konum P-denetleyicisi. Drone hep doğuya bakar.

Ayarlar için ayarlar.py'ye bakın (controllerArgs ve LABIRENT_* ortam değişkenleri).
"""
import json
import os
import sys
import threading

from controller import Supervisor

from algi import acik_yonler, sensorden_yone
from ayarlar import ayarlar
from ekran import (YAZI_GRI, YAZI_KIRMIZI, YAZI_KOYU, YAZI_MAVI, YAZI_TURUNCU, YAZI_YESIL,
                   Ekran, satir_bol, sayi)
from karar import (YON_TR, ArkaPlanKarar, SahteLLM, istemci_olustur, kullanici_mesaji, secenek_ozeti,
                   sistem_mesaji)
from labirent import hucre_bul, hucre_merkezi
from pid_controller import pid_velocity_fixed_height_controller
from pilot import Pilot
from ucus import govde_hizi, hedef_hizi, vardi_mi, yaw_hizi

KP = 2.0             # konum P kazancı (1/s); 1,5/0,4 ile hamle 2,4 sn, 2,0/0,5 ile 2,1 sn sürdü
VMAX = 0.5           # en yüksek yatay hız (m/s)
KALKIS_EK = 0.3      # yerden kesilene kadar irtifa hedefine eklenen pay (m), aşağıda açıklama
OLCUM_ADIM = 4       # algılamada ortalaması alınan adım sayısı
INIS_HIZI = 0.25     # m/s
SENSORLER = ('front', 'left', 'back', 'right')
GORUNTU_ARALIGI = 2.0  # LABIRENT_EKRAN verilirse kaç saniyede bir ekran görüntüsü


def hucre_metni(h):
    return f'({h[0]},{h[1]})'


class Drone:
    def __init__(self):
        self.robot = Supervisor()
        self.dt_ms = int(self.robot.getBasicTimeStep())
        self.a = ayarlar(sys.argv[1:], os.environ)
        self.motorlar = []
        for i, isaret in zip(range(1, 5), (-1, 1, -1, 1)):
            motor = self.robot.getDevice(f'm{i}_motor')
            motor.setPosition(float('inf'))
            motor.setVelocity(isaret)
            self.motorlar.append((motor, isaret))
        self.imu = self._ac('inertial_unit')
        self.gps = self._ac('gps')
        self.gyro = self._ac('gyro')
        self.mesafe = {ad: self._ac(f'range_{ad}') for ad in SENSORLER}
        self.pid = pid_velocity_fixed_height_controller()
        self.ekran = Ekran(self.robot, self.a.n, self.a.boy)
        isaret = self.robot.getFromDef('DRONE_ISARETI')
        self.isaret = isaret.getField('translation') if isaret else None

        self.durum = 'KALKIS'
        self.havada = False
        self.kalkti = False
        self.pilot = None
        self.onceki = None
        self.hedef = None
        self.hedef_z = self.a.irtifa
        self.motor_kapali = False
        self.olcumler = []
        self.okuma = None
        self.secim = None          # pilot.Adim
        self.karar = None          # karar.ArkaPlanKarar
        self.hareket = None        # (eski, yeni, yön)
        self.son_karar = None      # (kaynak, yön, ekran metni, süre, seçenekler, açıklama)
        self.son_durum = None      # son LLM sorusundaki hücre durumu
        self.sayac = {'llm': 0, 'yedek': 0, 'guvenlik': 0, 'tremaux': 0, 'otomatik': 0}
        self.kararlar = []         # her hamlenin kaydı (LLM'e giden mesaj ve ham cevap dahil)
        self.dusunme = 0.0         # biten DUSUN dönemlerinde geçen simülasyon süresi
        self.t_dusun = None
        self.gecisler = []         # [zaman, durum]: hız/tolerans ayarı için
        self.t_inis = None
        self.t_bitis = None
        self.basari = None
        self.neden = ''
        self.son_goruntu = None

        self.mod = self.a.mod
        self.verici = None
        self.isinma = 'yok'        # yok | bekliyor | hazir | hata
        self.isinma_hatasi = ''
        if self.mod == 'sahte':
            self.verici = SahteLLM()
        elif self.mod in ('llm', 'llm-kisitli'):
            self.verici = istemci_olustur(self.a.model, self.a.ollama, self.a.sure, self.a.gerekce,
                                          self.a.cekirdek)
            self.isinma = 'bekliyor'
            threading.Thread(target=self._isit, daemon=True).start()
        self.sistem = sistem_mesaji(self.a.n, getattr(self.verici, 'gerekce', False))

    # --- yardımcılar ---------------------------------------------------------
    def _ac(self, ad):
        cihaz = self.robot.getDevice(ad)
        cihaz.enable(self.dt_ms)
        return cihaz

    def _isit(self):
        try:
            self.verici.isit()
            self.isinma = 'hazir'
        except Exception as e:  # noqa: BLE001 - Ollama yoksa klasik moda geçilir
            self.isinma_hatasi = str(e)
            self.isinma = 'hata'

    def _merkez(self, hucre):
        return hucre_merkezi(hucre, self.a.n, self.a.boy)

    def _gec(self, durum, t):
        if self.durum == 'DUSUN':
            self.dusunme += t - self.t_dusun
        if durum == 'DUSUN':
            self.t_dusun = t
        self.durum = durum
        self.gecisler.append([round(t, 3), durum])

    def _ucus_suresi(self, t):
        """Düşünme hariç geçen süre. Hızlı modda LLM'in gerçek saat beklemesi
        simülasyonda çok uzun görünür; süre sınırı uçuşa uygulanır."""
        suren = t - self.t_dusun if self.durum == 'DUSUN' else 0.0
        return t - self.dusunme - suren

    # --- ana döngü -----------------------------------------------------------
    def calis(self):
        while self.robot.step(self.dt_ms) != -1:
            if not self.adim():
                break

    def adim(self):
        t = self.robot.getTime()
        x, y, z = self.gps.getValues()
        roll, pitch, yaw = self.imu.getRollPitchYaw()
        yaw_hiz = self.gyro.getValues()[2]
        if self.onceki is None:
            self.onceki = (x, y, t - self.dt_ms / 1000.0)
            baslangic = hucre_bul(x, y, self.a.n, self.a.boy)
            self.pilot = Pilot(self.a.n, baslangic, self.mod)
            self.hedef = self._merkez(baslangic)
        px, py, pt = self.onceki
        dt = t - pt
        self.konum, self.hiz, self.z = (x, y), ((x - px) / dt, (y - py) / dt), z
        self.onceki = (x, y, t)

        self._durum_isle(t, roll, pitch)
        self._ekrani_guncelle(t)
        if self.isaret:
            self.isaret.setSFVec3f([x, y, 0.012])
        self._goruntu_al(t)

        if self.motor_kapali:
            for motor, _ in self.motorlar:
                motor.setVelocity(0.0)
        else:
            komut = (0.0, 0.0) if (self.durum == 'KALKIS' and z < 0.1) else \
                hedef_hizi(self.konum, self.hedef, KP, VMAX)
            ileri, yan = govde_hizi(komut[0], komut[1], yaw)
            vx, vy = govde_hizi(self.hiz[0], self.hiz[1], yaw)
            guc = self.pid.pid(dt, ileri, yan, yaw_hizi(yaw), self.hedef_z,
                               roll, pitch, yaw_hiz, z, vx, vy)
            for (motor, isaret), g in zip(self.motorlar, guc):
                motor.setVelocity(isaret * float(g))

        if self.durum == 'BITTI' and self.a.cik and t - self.t_bitis > 1.0:
            self.robot.simulationQuit(0 if self.basari else 1)
            return False
        return True

    # --- durum makinesi ------------------------------------------------------
    def _durum_isle(self, t, roll, pitch):
        if self.durum == 'BITTI':
            return
        if self._ucus_suresi(t) > self.a.zaman_siniri:
            self._bitir(False, 'zaman aşımı', t)
            return
        if self.havada and self.durum != 'INIS' and (
                self.z < self.a.irtifa / 3 or abs(roll) > 1.0 or abs(pitch) > 1.0):
            self._bitir(False, 'düştü', t)
            return

        if self.durum == 'KALKIS':
            # Bitcraze PID'i 0,3 m'lik küçük irtifa hatasında kalkış itkisini integral
            # terimiyle yavaş biriktiriyor (drone 3,4 sn yerde bekledi). Yerden kesilene
            # kadar hedefi yükseltmek bunu ~2 sn'ye indiriyor; aşma ölçülmedi (en çok 0,275 m).
            if self.z >= 0.05:
                self.kalkti = True
            self.hedef_z = self.a.irtifa + (0.0 if self.kalkti else KALKIS_EK)
            if self.isinma == 'bekliyor':
                return
            if self.isinma == 'hata' and self.verici is not None:
                self.verici, self.mod = None, 'klasik'
                self.pilot.klasige_gec()
            if abs(self.z - self.a.irtifa) < 0.03 and vardi_mi(self.konum, self.hedef, self.hiz):
                self.havada = True
                self._gec('ALGILA', t)

        elif self.durum == 'ALGILA':
            self._algila(t)

        elif self.durum == 'DUSUN':
            if self.a.duraklat:
                self.karar.bekle()  # toplu koşu: simülasyon cevabı bekler
            cevap = self.karar.sonuc()
            if cevap is None:
                return
            kaynak, llm, neden = cevap
            if kaynak == 'llm':
                self._karar(t, 'llm', llm.yon, llm.gerekce, llm.sure, llm)
            else:
                yon, aciklama = self.pilot.yedek()
                self._karar(t, 'yedek', yon, f'{neden} · {aciklama}', self.karar.gecen())

        elif self.durum == 'HAREKET':
            if vardi_mi(self.konum, self.hedef, self.hiz):
                if self.pilot.hafiza.bitti:
                    self.t_inis = t
                    self._gec('INIS', t)
                else:
                    self._gec('ALGILA', t)

        elif self.durum == 'INIS':
            self.hedef_z = max(-0.05, self.a.irtifa - INIS_HIZI * (t - self.t_inis))
            if self.z < 0.04:
                self.motor_kapali = True
                self._bitir(True, 'çıkış bulundu', t)

    def _algila(self, t):
        hafiza = self.pilot.hafiza
        self.hedef = self._merkez(hafiza.hucre)
        if not vardi_mi(self.konum, self.hedef, self.hiz):
            self.olcumler.clear()
            return
        self.olcumler.append([self.mesafe[ad].getValue() for ad in SENSORLER])
        if len(self.olcumler) < OLCUM_ADIM:
            return
        ortalama = {ad: sum(o[i] for o in self.olcumler) / len(self.olcumler) for i, ad in enumerate(SENSORLER)}
        self.olcumler.clear()
        self.okuma = sensorden_yone(ortalama)
        acik = acik_yonler(self.okuma, self.konum, hafiza.hucre, self.a.n, self.a.boy)
        try:
            self.secim = self.pilot.adim(acik)
        except RuntimeError as e:
            self._bitir(False, f'Pilot: {e}', t)
            return
        if not self.secim.sor:
            self._karar(t, self.secim.kaynak, self.secim.yonler[0], self.secim.aciklama, 0.0)
            return
        durum = self.pilot.durum(self.okuma)
        self.son_durum = durum
        self.karar = ArkaPlanKarar(self.verici, self.sistem, kullanici_mesaji(durum),
                                   self.secim.yonler, durum, self.a.sure)
        self._gec('DUSUN', t)

    def _karar(self, t, kaynak, yon, gerekce, sure, cevap=None):
        self.sayac[kaynak] += 1
        kayit = {'t': round(t, 2), 'hucre': list(self.pilot.hafiza.hucre), 'secenekler': list(self.secim.yonler),
                 'kaynak': kaynak, 'yon': yon, 'gerekce': gerekce, 'sure': round(sure, 2)}
        if kaynak in ('llm', 'yedek'):
            kayit['istem'] = self.karar.kullanici
        if cevap is not None:
            kayit['ham'] = cevap.ham
            if cevap.sayac:
                kayit['sayac'] = cevap.sayac
        self.kararlar.append(kayit)
        if kaynak != 'otomatik':  # çıkmazdan zorunlu dönüş ekrandaki son kararı silmesin
            alt = gerekce
            if kaynak == 'llm':
                # gerekçe istenmediyse ekranda modelin o yön için gördüğü bilgi yazar
                secilen = [s for s in self.son_durum['secenekler'] if s['yon'] == yon]
                alt = f'“{gerekce}”' if gerekce else 'Gördüğü: ' + secenek_ozeti(secilen[0])
            self.son_karar = (kaynak, yon, alt, sure, list(self.secim.yonler), self.secim.aciklama)
        self._hareket(yon, t)

    def _hareket(self, yon, t):
        hafiza = self.pilot.hafiza
        eski = hafiza.hucre
        self.pilot.ilerle(yon)
        yeni = hafiza.hucre
        self.ekran.iz(eski, yeni, hafiza.gecis_sayisi(eski, yon))
        self.hedef = self._merkez(yeni)
        self.hareket = (eski, yeni, yon)
        self._gec('HAREKET', t)

    def _bitir(self, basari, neden, t):
        self._gec('BITTI', t)
        self.basari, self.neden, self.t_bitis = basari, neden, t
        if not basari:
            self.motor_kapali = True
        hafiza = self.pilot.hafiza
        sonuc = {
            'basari': basari, 'neden': neden, 'mod': self.mod, 'istenen_mod': self.a.mod,
            'model': self.a.model if self.a.mod in ('llm', 'llm-kisitli') else None,
            'sure_siniri_sn': self.a.sure, 'butce': self.pilot.butce,
            'sure_sn': round(t, 2), 'dusunme_sn': round(self.dusunme, 2),
            'ucus_sn': round(self._ucus_suresi(t), 2),
            'hamle': len(hafiza.hamleler), 'hamleler': ''.join(hafiza.hamleler),
            'ziyaret': len(hafiza.ziyaret), 'karar': dict(self.sayac),
            'isinma': self.isinma, 'isinma_hatasi': self.isinma_hatasi, 'kararlar': self.kararlar,
            'gecisler': self.gecisler,
        }
        print('SONUC ' + json.dumps(sonuc, ensure_ascii=False), flush=True)
        if self.a.sonuc:
            self.a.sonuc.parent.mkdir(parents=True, exist_ok=True)
            self.a.sonuc.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding='utf-8')

    # --- ekran ---------------------------------------------------------------
    def _baslik(self):
        if self.mod == 'llm':
            return f'LLM her hücrede karar veriyor · model: {self.a.model}'
        if self.mod == 'llm-kisitli':
            return f"LLM yalnız Trémaux'nun bıraktığı yönlerden seçiyor · model: {self.a.model}"
        if self.mod == 'sahte':
            return 'Sahte LLM (test modu, gerçek model değil)'
        if self.isinma == 'hata':
            return "Klasik mod: Ollama'ya ulaşılamadı, kararları Trémaux veriyor"
        return 'Klasik mod: kararları Trémaux kuralları veriyor'

    def _durum_metni(self, t):
        d = self.durum
        if d == 'KALKIS':
            if self.isinma == 'bekliyor':
                return f'Model hazırlanıyor (Ollama)… {sayi(t)} sn'
            return 'Kalkış'
        hafiza = self.pilot.hafiza
        h = hucre_metni(hafiza.hucre)
        if d == 'ALGILA':
            return f'Hücre {h}: duvarlar sensörlerle ölçülüyor'
        if d == 'DUSUN':
            kim = 'Sahte LLM' if self.mod == 'sahte' else 'LLM'
            return f'Hücre {h}: {kim} düşünüyor… {sayi(self.karar.gecen())} sn'
        if d == 'HAREKET':
            eski, yeni, yon = self.hareket
            if hafiza.bitti:
                return f'Çıkış görünüyor: {YON_TR[yon]} yönünden dışarı'
            return f'Hücre {hucre_metni(eski)} → {hucre_metni(yeni)} · {YON_TR[yon]}'
        if d == 'INIS':
            return 'Labirentten çıktı · iniş'
        ozet = f'{sayi(self.t_bitis)} sn · {len(hafiza.hamleler)} hamle'
        if self.mod != 'klasik':
            ozet += f" · LLM {self.sayac['llm']} karar · Yedek {self.sayac['yedek']}"
            if self.sayac['guvenlik']:
                ozet += f" · Güvenlik {self.sayac['guvenlik']}"
        return f'Çıkış bulundu: {ozet}' if self.basari else f'Durdu ({self.neden}): {ozet}'

    def _ekrani_guncelle(self, t):
        e = self.ekran
        e.etiket(0, self._baslik(), 0.012, 0.01, 0.045, YAZI_KOYU)
        e.etiket(1, self._durum_metni(t), 0.012, 0.062, 0.038, YAZI_KOYU)
        if self.son_karar:
            kaynak, yon, gerekce, sure, izinli, kural = self.son_karar
            if kaynak == 'llm':
                ust, renk, alt = f'Karar: {YON_TR[yon]} · LLM ({sayi(sure)} sn)', YAZI_MAVI, gerekce
            elif kaynak == 'yedek':
                kim = 'güvenlik katmanı' if self.pilot.tam_yetki else 'Trémaux'
                ust, renk, alt = f'Karar: {YON_TR[yon]} · YEDEK ({kim})', YAZI_TURUNCU, gerekce
            elif kaynak == 'guvenlik':
                ust, renk, alt = f'Karar: {YON_TR[yon]} · GÜVENLİK KATMANI', YAZI_TURUNCU, gerekce
            else:
                ust, renk, alt = f'Karar: {YON_TR[yon]} · Trémaux', YAZI_KOYU, gerekce
            satirlar = satir_bol(alt, 52) + ['', '']
            e.etiket(2, ust, 0.012, 0.107, 0.04, renk)
            e.etiket(3, satirlar[0], 0.012, 0.152, 0.035, YAZI_KOYU)
            e.etiket(4, satirlar[1], 0.012, 0.188, 0.035, YAZI_KOYU)
            e.etiket(5, 'Seçenekler: ' + ', '.join(YON_TR[y] for y in izinli) + f' · {kural}',
                     0.012, 0.228, 0.03, YAZI_GRI)
        # bitişte saat durur: sağ üstteki süre, durum satırındaki çıkış süresiyle aynı kalır
        e.etiket(10, f"Süre {sayi(self.t_bitis if self.durum == 'BITTI' else t)} sn", 0.78, 0.012, 0.045, YAZI_KOYU)
        if self.mod == 'klasik':
            sayilar = f"Trémaux {self.sayac['tremaux']} · Otomatik {self.sayac['otomatik']}"
        else:
            sayilar = f"LLM {self.sayac['llm']} · Yedek {self.sayac['yedek']} · Otomatik {self.sayac['otomatik']}"
            if self.sayac['guvenlik']:
                sayilar += f" · Güvenlik {self.sayac['guvenlik']}"
        e.etiket(11, sayilar, 0.78, 0.065, 0.034, YAZI_GRI)
        hafiza = self.pilot.hafiza
        e.etiket(12, f'Hamle {len(hafiza.hamleler)} · Gezilen hücre {len(hafiza.ziyaret)}',
                 0.78, 0.102, 0.034, YAZI_GRI)
        if self.durum == 'BITTI':
            if self.basari:
                e.etiket(20, 'ÇIKIŞ BULUNDU', 0.3, 0.45, 0.11, YAZI_YESIL, 'Arial Black')
            else:
                e.etiket(20, f'DURDU: {self.neden}', 0.3, 0.45, 0.08, YAZI_KIRMIZI, 'Arial Black')

    def _goruntu_al(self, t):
        if not self.a.ekran:
            return
        bitis = self.durum == 'BITTI' and t - self.t_bitis > 0.5
        if self.son_goruntu is not None and t - self.son_goruntu < GORUNTU_ARALIGI and not bitis:
            return
        if bitis and self.son_goruntu is not None and self.son_goruntu >= self.t_bitis + 0.5:
            return
        self.a.ekran.mkdir(parents=True, exist_ok=True)
        self.robot.exportImage(str(self.a.ekran / f'{t:07.2f}_{self.durum.lower()}.jpg'), 85)
        self.son_goruntu = t


if __name__ == '__main__':
    Drone().calis()
