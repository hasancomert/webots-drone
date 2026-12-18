"""Hücre kararı: LLM'e giden mesaj, Ollama istemcisi, sahte LLM ve süre sınırı.

LLM'e verilen seçenekleri pilot.py belirler: `llm` modunda bulunulan hücrenin
bütün açık yönleri, `llm-kisitli` modunda yalnız Trémaux'nun bıraktıkları.
Cevap JSON şemasıyla bu seçeneklerle sınırlanır. Cevap geçersizse ya da süre
sınırında gelmezse kararı güvenlik katmanı (ya da Trémaux) verir.
"""
import json
import random
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

YON_JSON = {'K': 'KUZEY', 'D': 'DOGU', 'G': 'GUNEY', 'B': 'BATI'}
JSON_YON = {v: k for k, v in YON_JSON.items()}
YON_TR = {'K': 'KUZEY', 'D': 'DOĞU', 'G': 'GÜNEY', 'B': 'BATI'}
# str.lower() Türkçe büyük I'yı 'i' yapar ('BATI' -> 'bati'); bu yüzden elle yazıldı.
YON_KUCUK = {'K': 'kuzey', 'D': 'doğu', 'G': 'güney', 'B': 'batı'}
SAYACLAR = ('total_duration', 'load_duration', 'prompt_eval_count', 'prompt_eval_duration',
            'eval_count', 'eval_duration')


class LLMHatasi(Exception):
    pass


@dataclass
class LLMCevabi:
    yon: str       # 'K' | 'D' | 'G' | 'B'
    gerekce: str
    sure: float    # saniye
    ham: str       # modelin ham cevabı
    sayac: dict = None  # Ollama'nın token ve süre sayaçları (varsa)


def sistem_mesaji(n, gerekce=False):
    """Amaç ve elde olan bilgi anlatılır; algoritma kuralı verilmez, kararı model verir.

    gerekce=False (varsayılan): model yalnız yönü yazar; CPU'da karar ~2,5 kat hızlanır.
    gerekce=True: model önce yönü, sonra kısa bir Türkçe sebep yazar. Cevap biçiminde
    kopyalanabilecek talimat cümlesi yok; küçük model onu gerekçe diye geri yazıyordu.
    """
    if gerekce:
        bicim = ('Cevabını yalnız JSON olarak ver: {"yon": "...", "gerekce": "..."}. "yon" '
                 'seçeneklerden biri olsun; "gerekce" bu yönü neden seçtiğini anlatan kısa bir '
                 'cümle olsun. Yalnız Türkçe yaz.')
    else:
        bicim = 'Cevabını yalnız JSON olarak ver: {"yon": "..."} ("yon" seçeneklerden biri).'
    return (
        f"Sen bir keşif drone'unun karar birimisin. {n}x{n} hücrelik bir labirentin içindesin "
        "ve dış duvardaki tek ÇIKIŞI arıyorsun. İç duvarların yerini bilmiyorsun; yalnız "
        "sensörlerinin bu hücrede gördüğünü ve kendi hafızanı biliyorsun. Her hücrede sana "
        "gidebileceğin yönler verilir (duvarlar listede yoktur); hangisine gideceğine sen "
        "karar verirsin. Amacın çıkışa olabildiğince az hamleyle ulaşmak.\n"
        "Her seçenekte şunlar yazar: çıkış olup olmadığı, komşu hücreye kaç kez gidildiği, "
        "o geçitten kaç kez geçtiğin, geldiğin yön olup olmadığı, koridorun ne kadar açık "
        "olduğu ve o yönde dış duvara kaç hücre kaldığı.\n" + bicim
    )


def secenek_bilgisi(s):
    """Bir seçenek için modele yazılan bilgi (ekranda da aynısı gösterilir)."""
    if s.get('cikis'):
        return 'ÇIKIŞ! Bu taraf labirentin dışına açılıyor.'
    gidis = 'hiç gidilmedi' if s['komsu_ziyaret'] == 0 else f"{s['komsu_ziyaret']} kez gidildi"
    geldigi = ' (geldiğin yön)' if s.get('geldigi') else ''
    return (f"komşu hücreye {gidis}, bu geçitten {s.get('gecis', 0)} kez geçtin{geldigi}, "
            f"koridor {s['koridor_m']:.1f} m açık, dış duvara {s['dis_duvar']} hücre")


def secenek_ozeti(s):
    """Aynı bilginin ekrana sığan kısa hâli (model gerekçe yazmadığında gösterilir)."""
    if s.get('cikis'):
        return 'bu yön ÇIKIŞ'
    gidis = 'hiç gidilmedi' if s['komsu_ziyaret'] == 0 else f"{s['komsu_ziyaret']} kez gidildi"
    geldigi = ' (geldiği yön)' if s.get('geldigi') else ''
    return (f"komşu {gidis} · geçit {s.get('gecis', 0)} kez{geldigi} · "
            f"koridor {s['koridor_m']:.1f} m · dış duvara {s['dis_duvar']}")


def kullanici_mesaji(durum):
    n = durum['n']
    satirlar = [
        f"Konum: hücre ({durum['hucre'][0]},{durum['hucre'][1]}), labirent {n}x{n}. "
        f"Ziyaret edilen hücre: {durum['ziyaret_sayisi']}/{n * n}.",
        'Seçenekler:',
    ]
    for s in durum['secenekler']:
        satirlar.append(f"- {YON_JSON[s['yon']]}: {secenek_bilgisi(s)}")
    if durum.get('son_hamleler'):
        satirlar.append('Son hamleler: ' + ', '.join(YON_JSON[y] for y in durum['son_hamleler']))
    satirlar.append('Hangi yönü seçiyorsun?')
    return '\n'.join(satirlar)


def _json_ayikla(metin):
    metin = re.sub(r'<think>.*?</think>', '', metin, flags=re.DOTALL).strip()
    try:
        return json.loads(metin)
    except json.JSONDecodeError:
        pass
    bas, son = metin.find('{'), metin.rfind('}')
    if bas != -1 and son > bas:
        try:
            return json.loads(metin[bas:son + 1])
        except json.JSONDecodeError:
            pass
    raise LLMHatasi('cevap JSON değil')


def cevabi_coz(metin, izinli, sure):
    veri = _json_ayikla(metin)
    if not isinstance(veri, dict):
        raise LLMHatasi('cevap JSON nesnesi değil')
    yon = JSON_YON.get(str(veri.get('yon', '')).strip().upper())
    if yon not in izinli:
        raise LLMHatasi(f"izinsiz yön: {veri.get('yon')!r}")
    gerekce = ' '.join(str(veri.get('gerekce', '')).split())[:120]
    return LLMCevabi(yon, gerekce, sure, metin)


class OllamaIstemcisi:
    def __init__(self, model, url='http://127.0.0.1:11434', zaman_asimi=10.0, sicaklik=0.2, tahmin=80,
                 gerekce=False, cekirdek=None):
        self.model = model
        self.gerekce = gerekce  # True: modelden yönün yanında kısa bir sebep de istenir
        self.cekirdek = cekirdek  # Ollama num_thread; None: Ollama kendi seçer
        self.url = url.rstrip('/')
        self.zaman_asimi = zaman_asimi
        self.sicaklik = sicaklik
        self.tahmin = tahmin
        # Sistem proxy'leri yerel Ollama'ya giden isteği bozmasın diye proxy'siz açıcı.
        self._acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def istek_govdesi(self, sistem, kullanici, izinli):
        # Ollama JSON şemasından dilbilgisi kurar: yön yalnız seçeneklerden biri olabilir,
        # gerekçe 100 karakterde kapanır (num_predict dolup JSON yarıda kesilmesin).
        ozellik = {'yon': {'type': 'string', 'enum': [YON_JSON[y] for y in izinli]}}
        if self.gerekce:
            ozellik['gerekce'] = {'type': 'string', 'maxLength': 100}
        return {
            'model': self.model,
            'messages': [{'role': 'system', 'content': sistem}, {'role': 'user', 'content': kullanici}],
            'stream': False,
            'format': {'type': 'object', 'properties': ozellik, 'required': list(ozellik)},
            # seed sabit: aynı durumda aynı cevap, koşular tekrar üretilebilir
            'options': self._secenekler({'temperature': self.sicaklik, 'num_predict': self.tahmin, 'seed': 0}),
            'keep_alive': '30m',
        }

    def _secenekler(self, secenekler):
        if self.cekirdek:
            secenekler['num_thread'] = self.cekirdek
        return secenekler

    def _gonder(self, govde, zaman_asimi=None):
        istek = urllib.request.Request(
            self.url + '/api/chat', data=json.dumps(govde).encode('utf-8'),
            headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with self._acici.open(istek, timeout=zaman_asimi or self.zaman_asimi) as cevap:
                return json.loads(cevap.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            raise LLMHatasi(f'Ollama HTTP {e.code}') from e
        except (urllib.error.URLError, OSError) as e:
            raise LLMHatasi(f'Ollama bağlantısı: {getattr(e, "reason", e)}') from e
        except json.JSONDecodeError as e:
            raise LLMHatasi('Ollama cevabı okunamadı') from e

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        t0 = time.monotonic()
        cevap = self._gonder(self.istek_govdesi(sistem, kullanici, izinli))
        try:
            metin = cevap['message']['content']
        except (KeyError, TypeError) as e:
            raise LLMHatasi('Ollama cevabında mesaj yok') from e
        sonuc = cevabi_coz(metin, izinli, time.monotonic() - t0)
        sonuc.sayac = {k: cevap[k] for k in SAYACLAR if k in cevap}
        return sonuc

    def isit(self, zaman_asimi=180.0):
        """Modeli belleğe yükler; ilk gerçek kararın yavaş olmaması için demodan önce çağrılır.

        Diskten ilk yükleme karar sınırından uzun sürebilir, bu yüzden kendi sınırı var.
        """
        t0 = time.monotonic()
        self._gonder({'model': self.model, 'messages': [{'role': 'user', 'content': 'merhaba'}],
                      'stream': False, 'options': self._secenekler({'num_predict': 1}), 'keep_alive': '30m'},
                     zaman_asimi)
        return time.monotonic() - t0


def istemci_olustur(model, url, sure, gerekce=False, cekirdek=None):
    """Controller ve araçların ortak Ollama istemcisi.

    HTTP sınırı = karar süre sınırı + 1 sn. Sınır aşılıp yedeğe geçildiğinde bırakılan istek
    kısa sürede kapanır ve Ollama onu iptal eder. Uzun bir HTTP sınırında Ollama bırakılan
    istekleri bitirmeye uğraşıyor, sonraki kararlar kuyrukta bekleyip zincirleme geç kalıyordu.
    """
    return OllamaIstemcisi(model, url=url, zaman_asimi=sure + 1.0, gerekce=gerekce, cekirdek=cekirdek)


class SahteLLM:
    """Ollama olmayan ortam ve testler için elle yazılmış sezgisel kural (gerçek LLM değildir).

    Sıra: çıkış, hiç gidilmemiş komşu, en az geçilen geçit, geldiği yön olmayan,
    uzun koridor, dış duvara yakın, sonra rastgele.
    """
    gerekce = True  # kendi sebebini her zaman yazar

    def __init__(self, gecikme=0.8, seed=0):
        self.gecikme = gecikme
        self.rng = random.Random(seed)

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        time.sleep(self.gecikme)
        bilgi = {s['yon']: s for s in (durum or {}).get('secenekler', [])}

        def puan(y):
            s = bilgi.get(y, {})
            return (not s.get('cikis', False), s.get('komsu_ziyaret', 0), s.get('gecis', 0),
                    s.get('geldigi', False), -s.get('koridor_m', 0.0), s.get('dis_duvar', 99), self.rng.random())

        yon = min(izinli, key=puan)
        secilen = bilgi.get(yon, {})
        if secilen.get('cikis'):
            gerekce = 'Çıkış görünüyor, dışarı çıkıyorum.'
        elif secilen.get('komsu_ziyaret', 0) == 0:
            gerekce = f'{YON_KUCUK[yon].capitalize()} tarafı hiç gezilmedi, oraya gidiyorum.'
        else:
            gerekce = f'En az gezilen yön {YON_KUCUK[yon]}.'
        return LLMCevabi(yon, gerekce, self.gecikme,
                         json.dumps({'gerekce': gerekce, 'yon': YON_JSON[yon]}, ensure_ascii=False))


class ArkaPlanKarar:
    """Kararı ayrı bir thread'de ister; simülasyon beklerken drone havada durur."""

    def __init__(self, verici, sistem, kullanici, izinli, durum, sure_siniri, saat=time.monotonic):
        self.izinli = list(izinli)
        self.kullanici = kullanici  # kayıt için: modele giden mesaj
        self.sure_siniri = sure_siniri
        self._saat = saat
        self._t0 = saat()
        self._cevap = None
        self._hata = None
        self._bitti = threading.Event()
        threading.Thread(target=self._calis, args=(verici, sistem, kullanici, durum), daemon=True).start()

    def _calis(self, verici, sistem, kullanici, durum):
        try:
            self._cevap = verici.karar_ver(sistem, kullanici, self.izinli, durum)
        except Exception as e:  # noqa: BLE001 - her hata yedeğe düşer
            self._hata = e
        finally:
            self._bitti.set()

    def gecen(self):
        return self._saat() - self._t0

    def bekle(self):
        """Cevap gelene ya da süre sınırı dolana kadar bekler.

        Toplu koşuda controller bu sırada simülasyonu ilerletmez; böylece Webots
        boşuna dönmez ve işlemci modele kalır.
        """
        while not self._bitti.is_set():
            kalan = self.sure_siniri - self.gecen()
            if kalan <= 0:
                return
            self._bitti.wait(kalan)

    def sonuc(self):
        if self._bitti.is_set():
            if self._hata is not None:
                return ('yedek', None, f'LLM hatası: {self._hata}')
            if self._cevap.yon not in self.izinli:
                return ('yedek', None, 'LLM izinsiz yön seçti')
            return ('llm', self._cevap, '')
        if self.gecen() >= self.sure_siniri:
            return ('yedek', None, f'{self.sure_siniri:g} sn içinde cevap gelmedi')
        return None
