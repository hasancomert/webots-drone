"""Kavşak kararı: LLM'e giden mesaj, Ollama istemcisi, sahte LLM ve süre sınırı.

LLM yalnız Trémaux'nun izin verdiği yönler arasından seçer. Cevap JSON
şemasıyla bu yönlerle sınırlanır. Cevap geçersizse ya da süre sınırında
gelmezse karar Trémaux'ya kalır (yedek).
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


class LLMHatasi(Exception):
    pass


@dataclass
class LLMCevabi:
    yon: str       # 'K' | 'D' | 'G' | 'B'
    gerekce: str
    sure: float    # saniye
    ham: str       # modelin ham cevabı


def sistem_mesaji(n):
    return (
        f"Sen bir keşif drone'unun karar birimisin. {n}x{n} hücrelik bir labirentin içindesin "
        "ve dış duvardaki ÇIKIŞI arıyorsun. İç duvarları bilmiyorsun; yalnız sensörlerinin "
        "gördüğünü ve kendi hafızanı biliyorsun. Sana yalnız güvenli seçenekler verilir. "
        "Amacın çıkışa olabildiğince az hücre gezerek ulaşmak: hiç gidilmemiş yerleri, uzun "
        "açık koridorları ve dış duvara yakın yönleri değerlendir.\n"
        'Cevabın yalnız JSON olsun: {"gerekce": "en fazla 12 kelimelik Türkçe tek cümle", '
        '"yon": "seçeneklerden biri"}'
    )


def kullanici_mesaji(durum):
    n = durum['n']
    satirlar = [
        f"Konum: hücre ({durum['hucre'][0]},{durum['hucre'][1]}), labirent {n}x{n}. "
        f"Ziyaret edilen hücre: {durum['ziyaret_sayisi']}/{n * n}.",
        'Seçenekler:',
    ]
    for s in durum['secenekler']:
        gidis = 'hiç gidilmedi' if s['komsu_ziyaret'] == 0 else f"{s['komsu_ziyaret']} kez gidildi"
        satirlar.append(f"- {YON_JSON[s['yon']]}: komşu hücreye {gidis}, koridor {s['koridor_m']:.1f} m açık, "
                        f"dış duvara {s['dis_duvar']} hücre")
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
    def __init__(self, model, url='http://127.0.0.1:11434', zaman_asimi=10.0, sicaklik=0.2, tahmin=80):
        self.model = model
        self.url = url.rstrip('/')
        self.zaman_asimi = zaman_asimi
        self.sicaklik = sicaklik
        self.tahmin = tahmin
        # Sistem proxy'leri yerel Ollama'ya giden isteği bozmasın diye proxy'siz açıcı.
        self._acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def istek_govdesi(self, sistem, kullanici, izinli):
        return {
            'model': self.model,
            'messages': [{'role': 'system', 'content': sistem}, {'role': 'user', 'content': kullanici}],
            'stream': False,
            'format': {
                'type': 'object',
                'properties': {
                    'gerekce': {'type': 'string'},
                    'yon': {'type': 'string', 'enum': [YON_JSON[y] for y in izinli]},
                },
                'required': ['gerekce', 'yon'],
            },
            'options': {'temperature': self.sicaklik, 'num_predict': self.tahmin},
            'keep_alive': '30m',
        }

    def _gonder(self, govde):
        istek = urllib.request.Request(
            self.url + '/api/chat', data=json.dumps(govde).encode('utf-8'),
            headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with self._acici.open(istek, timeout=self.zaman_asimi) as cevap:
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
        return cevabi_coz(metin, izinli, time.monotonic() - t0)

    def isit(self):
        """Modeli belleğe yükler; ilk gerçek kararın yavaş olmaması için demodan önce çağrılır."""
        t0 = time.monotonic()
        self._gonder({'model': self.model, 'messages': [{'role': 'user', 'content': 'merhaba'}],
                      'stream': False, 'options': {'num_predict': 1}, 'keep_alive': '30m'})
        return time.monotonic() - t0


class SahteLLM:
    """Ollama olmayan ortam için: basit sezgisel seçim ve yapay gecikme (gerçek LLM değildir)."""

    def __init__(self, gecikme=0.8, seed=0):
        self.gecikme = gecikme
        self.rng = random.Random(seed)

    def karar_ver(self, sistem, kullanici, izinli, durum=None):
        time.sleep(self.gecikme)
        bilgi = {s['yon']: s for s in (durum or {}).get('secenekler', [])}

        def puan(y):
            s = bilgi.get(y, {})
            return (s.get('komsu_ziyaret', 0), -s.get('koridor_m', 0.0), s.get('dis_duvar', 99), self.rng.random())

        yon = min(izinli, key=puan)
        if bilgi.get(yon, {}).get('komsu_ziyaret', 0) == 0:
            gerekce = f'{YON_TR[yon].capitalize()} tarafı hiç gezilmedi, oraya gidiyorum.'
        else:
            gerekce = f'En az gezilen yön {YON_TR[yon].lower()}.'
        return LLMCevabi(yon, gerekce, self.gecikme,
                         json.dumps({'gerekce': gerekce, 'yon': YON_JSON[yon]}, ensure_ascii=False))


class ArkaPlanKarar:
    """Kararı ayrı bir thread'de ister; simülasyon beklerken drone havada durur."""

    def __init__(self, verici, sistem, kullanici, izinli, durum, sure_siniri, saat=time.monotonic):
        self.izinli = list(izinli)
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
