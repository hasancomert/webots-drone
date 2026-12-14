"""Uçuş matematiği: dünya ↔ gövde hız dönüşümü, konum P-denetleyicisi, varış testi.

Bitcraze'in hız PID'i gövde eksenindeki hız komutlarını alır. Buradaki
fonksiyonlar hedef hücre merkezine doğru dünya ekseninde hız üretir ve onu
gövde eksenine çevirir. Webots'a bağımlı değildir, birim testlidir.
"""
import math


def govde_hizi(vx, vy, yaw):
    """Dünya eksenindeki (vx, vy) hızını gövde eksenine çevirir: (ileri, sola)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return (vx * c + vy * s, -vx * s + vy * c)


def hedef_hizi(konum, hedef, kp=1.5, vmax=0.5):
    """Hedefe doğru orantılı hız; vektörün boyu vmax'ı geçmez, yönü korunur."""
    vx = kp * (hedef[0] - konum[0])
    vy = kp * (hedef[1] - konum[1])
    boy = math.hypot(vx, vy)
    if boy > vmax:
        vx, vy = vx * vmax / boy, vy * vmax / boy
    return (vx, vy)


def yaw_hizi(yaw, hedef=0.0, kp=2.0, sinir=1.0):
    """Yönü hedefte tutan dönüş hızı; hata [-π, π] aralığına sarılır, kısa yoldan döner."""
    hata = math.atan2(math.sin(hedef - yaw), math.cos(hedef - yaw))
    return max(-sinir, min(sinir, kp * hata))


def vardi_mi(konum, hedef, hiz, tol=0.05, hiz_tol=0.08):
    """Hedefe tol metreden yakın ve yatay hız hiz_tol m/s'den düşükse varılmıştır."""
    return (math.hypot(hedef[0] - konum[0], hedef[1] - konum[1]) < tol
            and math.hypot(hiz[0], hiz[1]) < hiz_tol)
