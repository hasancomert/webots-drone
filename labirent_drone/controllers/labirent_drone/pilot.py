"""Pilot: drone her hücrede ölçtüğü açık taraflara göre bir sonraki adımı belirler.

Webots'tan bağımsızdır; Webots controller'ı ve 2B değerlendirme aracı
(tools/degerlendir_2b.py) aynı kodu kullanır.

Modlar:
  llm          Kararı LLM verir: bulunulan hücrenin açık yönleri sorulur (geldiği yön
               dahil). Tamamen gezilmiş kola açılan yön sorulmaz (guvenlik.gereksiz_mi):
               o kolun bütün hücreleri gezildi ve hiçbirinde çıkış yoktu; duvar gibi elenir.
               Sorulmadan gidilen hamleler (otomatik):
               - tek açık yön varsa (çıkmaz) oraya gidilir;
               - öbür açık yönlerin hepsi tamamen gezilmişse kalan tek yöne gidilir;
               - çıkış görülürse dışarı çıkılır (görev tamam);
               - model bilinen bir yönü seçerse, o yoldaki en yakın keşif noktasına kadar
                 sormadan gidilir (guvenlik.yon_rotasi). Bilinen hücrelerden geçerken yeni
                 bilgi yoktur; yolda tekrar sormak modelin fikir değiştirip gidip gelmesine
                 yol açıyordu.
  sahte        llm ile aynı akış; soruyu elle yazılmış sezgisel kural cevaplar
               (karar.SahteLLM). Ollama olmadan deneme ve test içindir.
  llm-kisitli  Önceki sürüm, karşılaştırma için: Trémaux yönleri eler, LLM yalnız
               Trémaux'nun eşit bıraktığı yönler arasından seçer.
  klasik       LLM yok, kararları Trémaux verir.

Güvenlik katmanı (llm ve sahte), kararı yalnız şu durumlarda modelden alır:
  - duvar yönleri ve tamamen gezilmiş kollar modele hiç sunulmaz;
  - cevap geçersizse ya da süre sınırında gelmezse o adımda guvenlik.kesif_yonu seçer;
  - drone aynı kapalı yolu üst üste iki kez gidiyorsa (2, 4 ya da 6 hamlelik: K, G, K, G
    ya da bir kareyi iki kez dönmek gibi) bir sonraki hamleyi kesif_yonu verir, sonra
    karar yine modelindir;
  - hamle sayısı bütçeyi (varsayılan 2·n²) doldurursa modele artık sorulmaz ve
    çıkışa kadar güvenlik katmanı sürer; böylece model döngüye girse de drone çıkar.
"""
from dataclasses import dataclass

from algi import durum_olustur
from guvenlik import kesif_yonu, yararli_yonler, yon_rotasi
from karar import YON_TR
from labirent import YONLER, icinde_mi, komsu
from tremaux import Tremaux

MODLAR = ('llm', 'llm-kisitli', 'sahte', 'klasik')
DONGU_BOYLARI = (2, 4, 6)  # döngü korumasının yakaladığı kapalı yol uzunlukları (hamle)
TAM_YETKI = ('llm', 'sahte')


@dataclass
class Adim:
    sor: bool       # True: seçenekler LLM'e sorulacak
    yonler: list    # sor=True ise seçenekler, değilse [gidilecek yön]
    kaynak: str     # sor=False ise kararın kaynağı: otomatik | tremaux | guvenlik
    aciklama: str   # ekranda ve kayıtta gösterilen açıklama


class Pilot:
    def __init__(self, n, baslangic, mod, butce=None, yol_takibi=True, gereksizi_ele=True):
        """yol_takibi=False: çıkışa ve seçilen hedefe otomatik gitme kapalı. gereksizi_ele=False:
        tamamen gezilmiş kollar da sorulur. İkisi de eski davranıştır; kayıtlı eski koşuları
        tekrar oynatmak için."""
        if mod not in MODLAR:
            raise ValueError(f'mod {MODLAR} içinden olmalı: {mod!r}')
        self.n = n
        self.mod = mod
        self.hafiza = Tremaux(n, baslangic)  # konum, ziyaret ve geçiş sayıları, Trémaux işaretleri
        self.butce = 2 * n * n if butce is None else butce
        self.yol_takibi = yol_takibi
        self.gereksizi_ele = gereksizi_ele
        self.guvenlik_modu = False
        self.rota = []  # modelin seçtiği keşif noktasına kalan hamleler
        self.son = None

    @property
    def tam_yetki(self):
        return self.mod in TAM_YETKI

    def klasige_gec(self):
        """Ollama'ya ulaşılamazsa kararları Trémaux verir. Yalnız ilk hamleden önce."""
        if self.hafiza.hamleler:
            raise RuntimeError('mod yalnız ilk hamleden önce değiştirilebilir')
        self.mod = 'klasik'

    def adim(self, acik):
        """Hücrede ölçülen açık taraflarla ({yön: açık mı}) bir sonraki adımı döndürür."""
        h = self.hafiza
        h.gozlem(acik)
        if self.tam_yetki:
            yonler = [y for y in YONLER if acik.get(y)]
            if not yonler:
                raise RuntimeError('hücrenin hiç açık tarafı yok')
            if self.rota and not acik.get(self.rota[0]):
                self.rota = []  # ölçüm haritayla uyuşmadı: yol bırakılır, karar yeniden verilir
            cikis = [y for y in yonler if not icinde_mi(komsu(h.hucre, y), self.n)]
            if cikis and self.yol_takibi:
                self.rota = []
                self.son = Adim(False, cikis[:1], 'otomatik', 'Çıkış görüldü: dışarı çıkıyor')
            elif self.guvenlik_modu or len(h.hamleler) >= self.butce:
                self.guvenlik_modu = True
                self.son = Adim(False, [kesif_yonu(h.acik, h.hucre, self.n)], 'guvenlik',
                                f'Güvenlik: {self.butce} hamlelik bütçe doldu, en yakın keşfedilmemiş yöne')
            elif self.rota:
                self.son = Adim(False, [self.rota.pop(0)], 'otomatik', 'Seçilen keşfedilmemiş yere gidiyor')
            elif len(yonler) == 1:
                self.son = Adim(False, yonler, 'otomatik', 'Çıkmaz: tek açık yön')
            elif len(yararli := self._yararli(yonler)) == 1:
                self.son = Adim(False, yararli, 'otomatik',
                                'Öbür yönler tamamen gezildi, çıkış orada olamaz: tek yön kaldı')
            elif boy := self._dongu():
                neden = ('iki hücre arasında gidip geliyor' if boy == 2
                         else f'aynı {boy} hamlelik döngüyü tekrarlıyor')
                self.son = Adim(False, [kesif_yonu(h.acik, h.hucre, self.n)], 'guvenlik',
                                f'Güvenlik: {neden}, en yakın keşfedilmemiş yöne')
            else:
                elenen = [YON_TR[y] for y in yonler if y not in yararli]
                self.son = Adim(True, yararli, '', f"{', '.join(elenen)} tamamen gezildi, sorulmadı"
                                if elenen else 'bütün açık yönler')
            return self.son
        s = h.secenekler()
        if s.tur != 'secim':
            self.son = Adim(False, s.izinli[:1], 'otomatik', s.kural)
        elif self.mod == 'llm-kisitli':
            self.son = Adim(True, list(s.izinli), '', s.kural)
        else:
            self.son = Adim(False, s.izinli[:1], 'tremaux', 'Trémaux: ilk izinli yön (K, D, G, B sırası)')
        return self.son

    def _yararli(self, yonler):
        """Sorulacak yönler: tamamen gezilmiş kollar elenir (gereksizi_ele kapalıysa hepsi)."""
        if not self.gereksizi_ele:
            return yonler
        return yararli_yonler(self.hafiza.acik, self.hafiza.hucre, yonler, self.n)

    def _dongu(self):
        """Son hamleler aynı kapalı yolu üst üste iki kez mi tekrarlıyor? Yolun boyu ya da None.

        Kapalı yol: başladığı hücreye döner (K sayısı = G sayısı, D sayısı = B sayısı). Böyle bir
        yolu ikinci kez giden drone yeni hücre görmez. Kapalı olmayan tekrar (D, K, D, K
        merdiveni) yeni hücrelere gittiği için döngü sayılmaz.
        """
        h = self.hafiza.hamleler
        for boy in DONGU_BOYLARI:
            son = h[-boy:]
            if (len(h) >= 2 * boy and h[-2 * boy:-boy] == son
                    and son.count('K') == son.count('G') and son.count('D') == son.count('B')):
                return boy
        return None

    def yedek(self):
        """LLM'in cevabı kullanılamadığında (geçersiz ya da geç) gidilecek yön ve açıklaması."""
        if self.tam_yetki:
            return kesif_yonu(self.hafiza.acik, self.hafiza.hucre, self.n), 'Güvenlik: en yakın keşfedilmemiş yön'
        return self.son.yonler[0], "Trémaux'nun ilk izinli yönü"

    def durum(self, okuma):
        """LLM'e gidecek durum: son adımda sorulan seçenekler ve onlar hakkında bilinenler."""
        return durum_olustur(self.hafiza, self.son.yonler, okuma, self.n)

    def ilerle(self, yon):
        if self.yol_takibi and self.tam_yetki and self.son is not None and self.son.sor:
            # modelin (ya da yedeğin) seçtiği bilinen yön: o yoldaki keşif noktasına sormadan gidilir
            self.rota = yon_rotasi(self.hafiza.acik, self.hafiza.hucre, yon, self.n)[1:]
        self.hafiza.ilerle(yon, serbest=self.tam_yetki)
        self.son = None
