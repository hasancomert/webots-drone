"""Pilot: drone her hücrede ölçtüğü açık taraflara göre bir sonraki adımı belirler.

Webots'tan bağımsızdır; Webots controller'ı ve 2B değerlendirme aracı
(tools/degerlendir_2b.py) aynı kodu kullanır.

Modlar:
  llm          Kararı LLM verir: bulunulan hücrenin BÜTÜN açık yönleri sorulur
               (geldiği yön dahil). Tek açık yön varsa (çıkmaz) sorulmadan oraya gidilir.
  sahte        llm ile aynı akış; soruyu elle yazılmış sezgisel kural cevaplar
               (karar.SahteLLM). Ollama olmadan deneme ve test içindir.
  llm-kisitli  Önceki sürüm, karşılaştırma için: Trémaux yönleri eler, LLM yalnız
               Trémaux'nun eşit bıraktığı yönler arasından seçer.
  klasik       LLM yok, kararları Trémaux verir.

Güvenlik katmanı (llm ve sahte), kararı yalnız şu durumlarda modelden alır:
  - duvar yönleri modele hiç sunulmaz;
  - cevap geçersizse ya da süre sınırında gelmezse o adımda guvenlik.kesif_yonu seçer;
  - drone iki hücre arasında gidip geliyorsa (son dört hamle K, G, K, G gibi) bir
    sonraki hamleyi kesif_yonu verir, sonra karar yine modelindir;
  - hamle sayısı bütçeyi (varsayılan 2·n²) doldurursa modele artık sorulmaz ve
    çıkışa kadar güvenlik katmanı sürer; böylece model döngüye girse de drone çıkar.
"""
from dataclasses import dataclass

from algi import durum_olustur
from guvenlik import kesif_yonu
from labirent import TERS, YONLER
from tremaux import Tremaux

MODLAR = ('llm', 'llm-kisitli', 'sahte', 'klasik')
TAM_YETKI = ('llm', 'sahte')


@dataclass
class Adim:
    sor: bool       # True: seçenekler LLM'e sorulacak
    yonler: list    # sor=True ise seçenekler, değilse [gidilecek yön]
    kaynak: str     # sor=False ise kararın kaynağı: otomatik | tremaux | guvenlik
    aciklama: str   # ekranda ve kayıtta gösterilen açıklama


class Pilot:
    def __init__(self, n, baslangic, mod, butce=None):
        if mod not in MODLAR:
            raise ValueError(f'mod {MODLAR} içinden olmalı: {mod!r}')
        self.n = n
        self.mod = mod
        self.hafiza = Tremaux(n, baslangic)  # konum, ziyaret ve geçiş sayıları, Trémaux işaretleri
        self.butce = 2 * n * n if butce is None else butce
        self.guvenlik_modu = False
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
            if self.guvenlik_modu or len(h.hamleler) >= self.butce:
                self.guvenlik_modu = True
                self.son = Adim(False, [kesif_yonu(h.acik, h.hucre, self.n)], 'guvenlik',
                                f'Güvenlik: {self.butce} hamlelik bütçe doldu, en yakın keşfedilmemiş yöne')
            elif len(yonler) == 1:
                self.son = Adim(False, yonler, 'otomatik', 'Çıkmaz: tek açık yön')
            elif self._gidip_geliyor():
                self.son = Adim(False, [kesif_yonu(h.acik, h.hucre, self.n)], 'guvenlik',
                                'Güvenlik: iki hücre arasında gidip geliyor, en yakın keşfedilmemiş yöne')
            else:
                self.son = Adim(True, yonler, '', 'bütün açık yönler')
            return self.son
        s = h.secenekler()
        if s.tur != 'secim':
            self.son = Adim(False, s.izinli[:1], 'otomatik', s.kural)
        elif self.mod == 'llm-kisitli':
            self.son = Adim(True, list(s.izinli), '', s.kural)
        else:
            self.son = Adim(False, s.izinli[:1], 'tremaux', 'Trémaux: ilk izinli yön (K, D, G, B sırası)')
        return self.son

    def _gidip_geliyor(self):
        """Son dört hamlenin her biri bir öncekinin tersi mi (K, G, K, G gibi)?"""
        son = self.hafiza.hamleler[-4:]
        return len(son) == 4 and all(TERS[son[i]] == son[i + 1] for i in range(3))

    def yedek(self):
        """LLM'in cevabı kullanılamadığında (geçersiz ya da geç) gidilecek yön ve açıklaması."""
        if self.tam_yetki:
            return kesif_yonu(self.hafiza.acik, self.hafiza.hucre, self.n), 'Güvenlik: en yakın keşfedilmemiş yön'
        return self.son.yonler[0], "Trémaux'nun ilk izinli yönü"

    def durum(self, okuma):
        """LLM'e gidecek durum: son adımda sorulan seçenekler ve onlar hakkında bilinenler."""
        return durum_olustur(self.hafiza, self.son.yonler, okuma, self.n)

    def ilerle(self, yon):
        self.hafiza.ilerle(yon, serbest=self.tam_yetki)
        self.son = None
