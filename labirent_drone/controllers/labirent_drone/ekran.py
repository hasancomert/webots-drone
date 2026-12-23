"""Ekran: 3D görüntünün üstündeki etiketler ve zemindeki geçiş izleri.

Webots R2023b'de ekran görüntüsüyle görülenler:
- Türkçe karakterler (ı, ş, ğ, İ) Arial ile doğru çiziliyor.
- Etiket içinde '\\n' kullanılınca yeni satırın ilk harfi kayboluyor; bu yüzden
  her satır ayrı bir etikettir.

İzler: bir kez geçilen geçit mavi, iki kez geçilen kırmızı şerit (Trémaux işaretleri).
"""
from labirent import hucre_merkezi
from pilot import TAM_YETKI

MAVI = (0.15, 0.4, 0.95)
KIRMIZI = (0.9, 0.15, 0.15)
IZ_GENISLIK = 0.08
IZ_KALINLIK = 0.002
IZ_Z = (0.006, 0.008)  # kırmızı mavinin üstünde: kesişmede titreme olmasın

YAZI_KOYU = 0x1F2937
YAZI_GRI = 0x4B5563
YAZI_MAVI = 0x1D4ED8
YAZI_TURUNCU = 0xC2410C
YAZI_YESIL = 0x15803D
YAZI_KIRMIZI = 0xB91C1C


def sayi(x):
    """Türkçe ondalık: 1.26 -> '1,3'."""
    return f'{x:.1f}'.replace('.', ',')


def _s(v):
    metin = f'{v:.4f}'.rstrip('0').rstrip('.')
    return '0' if metin == '-0' else metin


def renk_metni(renk):
    return ' '.join(_s(c) for c in renk)


def satir_bol(metin, en_fazla, satir_sayisi=2):
    """Kelime sınırından en çok `satir_sayisi` satıra böler; taşarsa son satır '…' ile biter."""
    satirlar, simdiki = [], ''
    for kelime in metin.split():
        aday = f'{simdiki} {kelime}' if simdiki else kelime
        if len(aday) <= en_fazla:
            simdiki = aday
            continue
        if simdiki:
            satirlar.append(simdiki)
        simdiki = kelime
    if simdiki:
        satirlar.append(simdiki)
    satirlar = [s if len(s) <= en_fazla else s[:en_fazla - 1] + '…' for s in satirlar]
    if len(satirlar) <= satir_sayisi:
        return satirlar
    son = satirlar[satir_sayisi - 1].split()
    while son and len(' '.join(son)) + 1 > en_fazla:
        son.pop()
    sonuncu = ' '.join(son) + '…' if son else satirlar[satir_sayisi - 1][:en_fazla - 1] + '…'
    return satirlar[:satir_sayisi - 1] + [sonuncu]


def sayac_satirlari(mod, sayac):
    """Sağ üstteki karar sayaçları. Sağ sütun dar olduğu için güvenlik sayacı ayrı satırdadır."""
    if mod == 'klasik':
        return [f"Trémaux {sayac['tremaux']} · Otomatik {sayac['otomatik']}"]
    kim = 'Sahte' if mod == 'sahte' else 'LLM'
    satirlar = [f"{kim} {sayac['llm']} · Yedek {sayac['yedek']} · Otomatik {sayac['otomatik']}"]
    if sayac['guvenlik']:
        satirlar.append(f"Güvenlik katmanı {sayac['guvenlik']}")
    return satirlar


def bitis_ozeti(mod, sure, hamle, sayac):
    """Bitişte durum satırındaki özet: süre, hamle ve modda kararları kimin verdiği."""
    ozet = f'{sayi(sure)} sn · {hamle} hamle'
    if mod != 'klasik':
        kim = 'Sahte LLM' if mod == 'sahte' else 'LLM'
        ozet += f" · {kim} {sayac['llm']} karar · Yedek {sayac['yedek']}"
        if sayac['guvenlik']:
            ozet += f" · Güvenlik {sayac['guvenlik']}"
    return ozet


def hareket_eki(aciklama):
    """Otomatik hamlede durum satırının sonuna eklenen kısa neden. Karar bloğu otomatik hamlede
    son model kararını göstermeye devam ettiği için, drone'un neden o yöne gittiği buradan okunur."""
    if aciklama.startswith('Seçilen'):
        return ' · seçilen yere gidiyor'
    if aciklama.startswith('Öbür yönler tamamen gezildi'):
        return ' · öbür yollar tamamen gezildi'
    return ''


def karar_basligi(mod, kaynak, yon_tr, sure):
    """Son kararın başlığı ve rengi. Sahte modda kararı LLM değil elle yazılmış kural verir."""
    if kaynak == 'llm':
        kim = 'Sahte LLM' if mod == 'sahte' else 'LLM'
        return f'Karar: {yon_tr} · {kim} ({sayi(sure)} sn)', YAZI_MAVI
    if kaynak == 'yedek':
        kim = 'güvenlik katmanı' if mod in TAM_YETKI else 'Trémaux'
        return f'Karar: {yon_tr} · YEDEK ({kim})', YAZI_TURUNCU
    if kaynak == 'guvenlik':
        return f'Karar: {yon_tr} · GÜVENLİK KATMANI', YAZI_TURUNCU
    return f'Karar: {yon_tr} · Trémaux', YAZI_KOYU


def iz_adi(a, b):
    """Geçidin DEF adı; iki yönden de aynıdır. Dış hücrelerdeki eksi işaret 'm' olur."""
    p, q = sorted([a, b])
    return 'IZ_' + '_'.join(str(v).replace('-', 'm') for v in (*p, *q))


def iz_dugumu(a, b, kez, n, boy):
    """a ile b hücre merkezleri arasındaki zemin şeridi (Webots düğüm metni)."""
    (ax, ay), (bx, by) = hucre_merkezi(a, n, boy), hucre_merkezi(b, n, boy)
    uzun = boy + IZ_GENISLIK  # şeritler merkezlerde üst üste biner, çizgi kesintisiz görünür
    sx, sy = (uzun, IZ_GENISLIK) if a[1] == b[1] else (IZ_GENISLIK, uzun)
    renk, z = (MAVI, IZ_Z[0]) if kez < 2 else (KIRMIZI, IZ_Z[1])
    isima = renk_metni(tuple(c * 0.35 for c in renk))
    return (f'DEF {iz_adi(a, b)} Pose {{ translation {_s((ax + bx) / 2)} {_s((ay + by) / 2)} {_s(z)} '
            f'children [ Shape {{ appearance PBRAppearance {{ baseColor {renk_metni(renk)} roughness 1 '
            f'metalness 0 emissiveColor {isima} }} geometry Box {{ size {_s(sx)} {_s(sy)} {_s(IZ_KALINLIK)} }} }} ] }}')


class Ekran:
    """Supervisor üzerinden etiket ve iz çizer; aynı etiketi tekrar göndermez."""

    def __init__(self, robot, n, boy):
        self.robot = robot
        self.n = n
        self.boy = boy
        self._etiketler = {}
        self._kok = robot.getRoot().getField('children')

    def etiket(self, kimlik, metin, x, y, boyut=0.042, renk=YAZI_KOYU, yazi='Arial'):
        anahtar = (metin, x, y, boyut, renk, yazi)
        if self._etiketler.get(kimlik) == anahtar:
            return
        self._etiketler[kimlik] = anahtar
        self.robot.setLabel(kimlik, metin, x, y, boyut, renk, 0.0, yazi)

    def sil(self, kimlik):
        self.etiket(kimlik, '', 0.0, 0.0)

    def iz(self, a, b, kez):
        eski = self.robot.getFromDef(iz_adi(a, b))
        if eski is not None:
            eski.remove()
        self._kok.importMFNodeFromString(-1, iz_dugumu(a, b, kez, self.n, self.boy))
