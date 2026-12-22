"""Seed'den Webots R2023b dünyası (.wbt) üretir.

Kullanım (labirent_drone klasöründen):
    python tools/dunya_uret.py --n 5 --seed 7 [--dongu 2] [--cikti worlds/x.wbt] [--mod llm] [--model M]

Dünyada zemin, labirent tabanı ve hücre çizgileri, her kapalı kenar için bir duvar
(Solid, üstünde açık renk başlık), köşe direkleri, başlangıç pedi, çıkış işareti
(yeşil kapı ve zemin), Crazyflie (altında turuncu halka), ışıklar ve kamera açısı
bulunur. Taban, çizgiler, başlıklar ve halka yalnız görseldir (boundingObject yok):
sensörler ve fizik onları görmez. Drone'a controllerArgs ile yalnız N, hücre boyu ve irtifa verilir;
duvarların yeri verilmez, drone onları sensörleriyle bulur.

Dosya her zaman UTF-8 ve '\\n' satır sonuyla yazılır. (PowerShell'de '>' ile
yönlendirme UTF-16 yazar ve Webots dosyayı okuyamaz; bu yüzden --cikti var.)
"""
import argparse
import math
import sys
from pathlib import Path

PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJE / 'controllers' / 'labirent_drone'))

from labirent import ADIM, Labirent, hucre_merkezi, komsu  # noqa: E402

DUVAR_KALINLIK = 0.04
DIREK_KALINLIK = 0.05
KAPI_YUKSEKLIK = 0.8
BAKIS_ACISI = math.radians(62)   # kameranın yatayla açısı (duvarlar hücre ortasını kapatmasın)
GORUS_ACISI = 0.95               # Viewpoint.fieldOfView (geniş pencerede yatay açı)
UZAKLIK_KATSAYISI = 3.1          # kamera uzaklığı = katsayı × labirent kenarı
ZEMIN_KATSAYISI = 7              # zemin kenarı = katsayı × labirent kenarı
# Kadraj, iğne deliği kamera hesabıyla seçildi: 1,4-1,78 en/boy oranında labirent
# görüntünün alt ~%70'ine sığar, üstteki ~%25'lik bant yazılara kalır. Zemin,
# 0,8-2,4 oranlı her pencerede görüntünün tamamını kaplar: yazılar hep açık renk
# zeminin üstüne düşer, makineye göre değişen arka plan dokusu görünmez.

R2023B = 'https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects'
PROTOLAR = (
    f'{R2023B}/objects/backgrounds/protos/TexturedBackground.proto',
    f'{R2023B}/objects/backgrounds/protos/TexturedBackgroundLight.proto',
    f'{R2023B}/objects/floors/protos/Floor.proto',
    f'{R2023B}/robots/bitcraze/crazyflie/protos/Crazyflie.proto',
)

RENK_ZEMIN = (0.86, 0.88, 0.91)      # labirentin dışı (yazılar bunun üstüne düşer)
RENK_TABAN = (0.985, 0.98, 0.965)    # labirentin tabanı
RENK_IZGARA = (0.8, 0.83, 0.88)      # hücre çizgileri
RENK_DUVAR = (0.33, 0.49, 0.78)
RENK_DUVAR_UST = (0.8, 0.87, 0.97)
RENK_DIREK = (0.17, 0.25, 0.42)
RENK_CIKIS = (0.1, 0.72, 0.3)
RENK_BASLANGIC = (0.96, 0.76, 0.15)
RENK_HALKA = (1.0, 0.5, 0.05)
IZGARA_GENISLIK = 0.012
BASLIK_YUKSEKLIK = 0.012
# Ana ışık neredeyse tepeden ve güneyden gelir: gölgeler kısa ve kuzeye (kameradan uzağa)
# düşer, duvarların kameraya bakan yüzü aydınlık kalır. Arka plan ışığı yalnız dolgu.
ANA_ISIK_YONU = (0.12, 0.35, -1)


def _s(v):
    """Sayıyı kısa ve kararlı yazar: 0.30000000000000004 -> 0.3, -0.0 -> 0."""
    metin = f'{v:.4f}'.rstrip('0').rstrip('.')
    return '0' if metin == '-0' else metin


def _uclu(a, b, c):
    return f'{_s(a)} {_s(b)} {_s(c)}'


def _gorunum(renk, puruz=0.7, isima=None):
    satirlar = [f'baseColor {_uclu(*renk)}', f'roughness {_s(puruz)}', 'metalness 0']
    if isima:
        satirlar.append(f'emissiveColor {_uclu(*isima)}')
    return 'PBRAppearance { ' + ' '.join(satirlar) + ' }'


def _sekil(gorunum, geometri, translation):
    return (f'Pose {{ translation {translation} children [ '
            f'Shape {{ appearance {gorunum} geometry {geometri} }} ] }}')


def _duvar(hucre, yon, n, boy, h, ilk):
    cx, cy = hucre_merkezi(hucre, n, boy)
    dx, dy = ADIM[yon]
    uzun = boy - DIREK_KALINLIK
    sx, sy = (uzun, DUVAR_KALINLIK) if dy else (DUVAR_KALINLIK, uzun)
    kutu = f'Box {{ size {_uclu(sx, sy, h)} }}'
    gorunum = f'DEF DUVAR {_gorunum(RENK_DUVAR)}' if ilk else 'USE DUVAR'
    ust = f'DEF DUVAR_UST {_gorunum(RENK_DUVAR_UST, puruz=0.5)}' if ilk else 'USE DUVAR_UST'
    pay = 0.006  # başlık duvardan biraz geniş ve 1 mm yüksek: üst kenar çizgi gibi görünür
    baslik = _sekil(ust, f'Box {{ size {_uclu(sx + (pay if sx < sy else 0), sy + (pay if sy < sx else 0), BASLIK_YUKSEKLIK)} }}',
                    _uclu(0, 0, h / 2 - BASLIK_YUKSEKLIK / 2 + 0.001))
    return (
        'Solid {\n'
        f'  translation {_uclu(cx + dx * boy / 2, cy + dy * boy / 2, h / 2)}\n'
        f'  children [\n    Shape {{ appearance {gorunum} geometry {kutu} }}\n    {baslik}\n  ]\n'
        f'  boundingObject {kutu}\n'
        f'  name "duvar_{hucre[0]}_{hucre[1]}_{yon}"\n'
        '}\n')


def _direkler(n, boy, h):
    yarim = n * boy / 2
    direk_h = h + 0.01
    satirlar = []
    for k in range(n + 1):
        for m in range(n + 1):
            ilk = not satirlar
            gorunum = f'DEF DIREK {_gorunum(RENK_DIREK)}' if ilk else 'USE DIREK'
            kutu = (f'DEF DIREK_KUTU Box {{ size {_uclu(DIREK_KALINLIK, DIREK_KALINLIK, direk_h)} }}'
                    if ilk else 'USE DIREK_KUTU')
            satirlar.append('        ' + _sekil(gorunum, kutu,
                                                _uclu(-yarim + k * boy, -yarim + m * boy, direk_h / 2)))
    return (
        'Solid {\n'
        '  children [\n    DEF DIREKLER Group {\n      children [\n'
        + '\n'.join(satirlar) +
        '\n      ]\n    }\n  ]\n'
        '  boundingObject USE DIREKLER\n'
        '  name "direkler"\n'
        '}\n')


def _cikis_isareti(lab, boy):
    hucre, yon = lab.cikis
    ox, oy = hucre_merkezi(komsu(hucre, yon), lab.n, boy)
    dx, dy = ADIM[yon]
    px, py = -dy, dx                     # açıklık boyunca birim vektör
    yaricap = 0.04
    kx, ky = -dx * boy / 2, -dy * boy / 2  # açıklığın ortası (işarete göre)
    gorunum = _gorunum(RENK_CIKIS, puruz=0.5, isima=(0.0, 0.25, 0.08))
    cubuk = boy + 2 * yaricap
    parcalar = [
        _sekil(f'DEF CIKIS {gorunum}', f'Box {{ size {_uclu(boy - 0.08, boy - 0.08, 0.004)} }}',
               _uclu(0, 0, 0.002)),
        _sekil('USE CIKIS', f'DEF KAPI_DIREGI Cylinder {{ height {_s(KAPI_YUKSEKLIK)} radius {_s(yaricap)} }}',
               _uclu(kx + px * boy / 2, ky + py * boy / 2, KAPI_YUKSEKLIK / 2)),
        _sekil('USE CIKIS', 'USE KAPI_DIREGI',
               _uclu(kx - px * boy / 2, ky - py * boy / 2, KAPI_YUKSEKLIK / 2)),
        _sekil('USE CIKIS', f'Box {{ size {_uclu(abs(px) * cubuk or 0.06, abs(py) * cubuk or 0.06, 0.06)} }}',
               _uclu(kx, ky, KAPI_YUKSEKLIK)),
    ]
    return (
        'DEF CIKIS_ISARETI Pose {\n'
        f'  translation {_uclu(ox, oy, 0)}\n'
        '  children [\n' + '\n'.join('    ' + p for p in parcalar) + '\n  ]\n'
        '}\n')


def _taban(n, boy):
    """Labirentin altında açık renk taban ve hücre çizgileri (z: taban 0-1 mm, çizgiler 1-2 mm)."""
    kenar = n * boy
    yarim = kenar / 2
    parcalar = [_sekil(_gorunum(RENK_TABAN, puruz=1), f'Box {{ size {_uclu(kenar + 0.1, kenar + 0.1, 0.001)} }}',
                       _uclu(0, 0, 0.0005))]
    for k in range(1, n):
        c = -yarim + k * boy
        for ilk, (sx, sy, x, y) in enumerate(((IZGARA_GENISLIK, kenar, c, 0), (kenar, IZGARA_GENISLIK, 0, c))):
            gorunum = f'DEF IZGARA {_gorunum(RENK_IZGARA, puruz=1)}' if k == 1 and ilk == 0 else 'USE IZGARA'
            parcalar.append(_sekil(gorunum, f'Box {{ size {_uclu(sx, sy, 0.001)} }}', _uclu(x, y, 0.0015)))
    return ('DEF TABAN Pose {\n  children [\n' + '\n'.join('    ' + p for p in parcalar) + '\n  ]\n}\n')


def _isiklar():
    x, y, z = ANA_ISIK_YONU
    return ('TexturedBackground {\n}\n'
            'TexturedBackgroundLight {\n  luminosity 0.6\n  castShadows FALSE\n}\n'
            'DEF ANA_ISIK DirectionalLight {\n  ambientIntensity 0.3\n'
            f'  direction {_uclu(x, y, z)}\n  intensity 1.6\n  castShadows TRUE\n}}\n')


def _baslangic_pedi(lab, boy):
    bx, by = hucre_merkezi(lab.baslangic, lab.n, boy)
    return ('DEF BASLANGIC_PEDI ' + _sekil(_gorunum(RENK_BASLANGIC, puruz=1),
                                          'Cylinder { height 0.002 radius 0.2 }', _uclu(bx, by, 0.003)) + '\n')


def _drone_isareti(lab, boy):
    """Drone'un altında zeminde yumuşak gölge diski; controller her adımda drone'un x, y'sine
    taşır. Havadaki turuncu halkayla birlikte drone'un yerini ve yüksekliğini gösterir."""
    bx, by = hucre_merkezi(lab.baslangic, lab.n, boy)
    gorunum = 'PBRAppearance { baseColor 0.12 0.15 0.22 transparency 0.55 roughness 1 metalness 0 }'
    return 'DEF DRONE_ISARETI ' + _sekil(gorunum, 'Cylinder { height 0.002 radius 0.1 }', _uclu(bx, by, 0.012)) + '\n'


def _drone_halkasi():
    """Crazyflie'nin extensionSlot'una giden turuncu parlak halka (disk): ~10 cm'lik drone
    uzak kamerada seçilsin. boundingObject yok: fizik ve mesafe sensörleri görmez."""
    gorunum = (f'PBRAppearance {{ baseColor {_uclu(*RENK_HALKA)} roughness 0.6 '
               'metalness 0 emissiveColor 1 0.42 0 }')
    return ('  extensionSlot [\n'
            f'    DEF HALKA {_sekil(gorunum, "Cylinder { height 0.004 radius 0.095 subdivision 36 }", "0 0 0.004")}\n'
            '  ]\n')


def _viewpoint(n, boy):
    """Kamera güneyde, merkezin yarım hücre kuzeyine aşağı doğru bakar.

    Dönüş = Rz(90°)·Ry(açı), eksen-açı biçiminde. Hedefin kuzeye kayması
    labirenti görüntüde aşağı iter, üstte yazılara yer açar.
    """
    t = BAKIS_ACISI
    aci = math.acos((math.cos(t) - 1) / 2)
    ex, ey, ez = -math.sin(t), math.sin(t), 1 + math.cos(t)
    norm = math.sqrt(ex * ex + ey * ey + ez * ez)
    uzaklik = UZAKLIK_KATSAYISI * n * boy
    return (
        'Viewpoint {\n'
        f'  orientation {_uclu(ex / norm, ey / norm, ez / norm)} {_s(aci)}\n'
        f'  position {_uclu(0, boy / 2 - uzaklik * math.cos(t), uzaklik * math.sin(t))}\n'
        f'  fieldOfView {_s(GORUS_ACISI)}\n'
        '}\n')


def dunya_metni(lab, boy=0.6, duvar_h=0.5, irtifa=0.3, ayarlar=()):
    """Labirentin Webots dünyasını metin olarak döndürür."""
    bx, by = hucre_merkezi(lab.baslangic, lab.n, boy)
    argumanlar = [f'--n={lab.n}', f'--boy={boy:g}', f'--irtifa={irtifa:g}', *ayarlar]
    zemin = ZEMIN_KATSAYISI * lab.n * boy
    parcalar = [
        '#VRML_SIM R2023b utf8\n\n' + ''.join(f'EXTERNPROTO "{p}"\n' for p in PROTOLAR),
        'WorldInfo {\n'
        f'  info [\n    "Labirent drone: {lab.n}x{lab.n}, seed {lab.seed}"\n'
        '    "tools/dunya_uret.py ile uretildi"\n  ]\n'
        '  title "Labirent Drone"\n'
        '}\n',
        _viewpoint(lab.n, boy),
        _isiklar(),
        f'Floor {{\n  size {_s(zemin)} {_s(zemin)}\n  appearance {_gorunum(RENK_ZEMIN, puruz=1)}\n}}\n',
        _taban(lab.n, boy),
        _baslangic_pedi(lab, boy),
        _drone_isareti(lab, boy),
        _cikis_isareti(lab, boy),
        _direkler(lab.n, boy, duvar_h),
        ''.join(_duvar(c, y, lab.n, boy, duvar_h, ilk=(k == 0))
                for k, (c, y) in enumerate(lab.kapali_kenarlar())),
        'Crazyflie {\n'
        f'  translation {_uclu(bx, by, 0.015)}\n'
        '  controller "labirent_drone"\n'
        '  controllerArgs [\n' + ''.join(f'    "{a}"\n' for a in argumanlar) + '  ]\n'
        '  supervisor TRUE\n'
        + _drone_halkasi() +
        '}\n',
    ]
    return ''.join(parcalar)


def wbproj_metni():
    """Dünyanın .wbproj dosyası: drone kamerasının sol üstteki siyah kutusunu gizler.

    R2023b'de bu satırla kutunun gizlendiği ekran görüntüsüyle doğrulandı. Webots
    pencere düzenini kapanışta bu dosyaya kendisi yazar.
    """
    return 'Webots Project File version R2023b\nrenderingDevicePerspectives: Crazyflie:camera;0;1;0;0\n'


def dunya_yaz(cikti, metin):
    """Dünyayı UTF-8/LF yazar; yanında .wbproj yoksa onu da yazar (kullanıcının düzenini ezmez)."""
    cikti = Path(cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(metin, encoding='utf-8', newline='\n')
    proje = cikti.with_name(f'.{cikti.stem}.wbproj')
    if not proje.exists():
        proje.write_text(wbproj_metni(), encoding='utf-8', newline='\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description="Seed'den labirent dünyası (.wbt) üretir.")
    ap.add_argument('--n', type=int, default=5, help='labirent kenarı (hücre)')
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--dongu', type=int, default=2, help='DFS ağacına eklenecek fazladan geçit')
    ap.add_argument('--cikti', type=Path, help='varsayılan: worlds/labirent_s<seed>.wbt')
    ap.add_argument('--mod', choices=('llm', 'klasik', 'sahte'))
    ap.add_argument('--model', help='Ollama model adı')
    a = ap.parse_args(argv)
    lab = Labirent(a.n, a.seed, a.dongu)
    ayarlar = ([f'--mod={a.mod}'] if a.mod else []) + ([f'--model={a.model}'] if a.model else [])
    cikti = a.cikti or PROJE / 'worlds' / f'labirent_s{a.seed}.wbt'
    dunya_yaz(cikti, dunya_metni(lab, ayarlar=ayarlar))
    print(f'{cikti}: {a.n}x{a.n}, seed {a.seed}, en kısa yol {lab.en_kisa_yol()} hamle, '
          f'{len(lab.kapali_kenarlar())} duvar')


if __name__ == '__main__':
    main()
