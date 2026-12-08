# Kurulum

İki ortam kullanıyoruz (bkz. [tasarim.md](tasarim.md), "Kararlar"):

- **Linux bulut container'ı:** geliştirme ve toplu maçlar. Görüntüsüz çalışır ve resmi bayrakları kullanır.
- **Windows laptop:** doğrulama maçları ve video.

## Windows

1. **Webots R2023b:** <https://github.com/cyberbotics/webots/releases/download/R2023b/webots-R2023b_setup.exe> (~270 MB). Dosyayı çalıştırıp kurulumu tamamla. Windows SmartScreen uyarı verebilir; Webots belgesi bu durumu anlatıyor.
2. **Python 3.10, 64-bit:** python.org'daki 3.10.11 Windows kurulum dosyası. Kurulum sırasında `py` başlatıcısı da gelir. 3.11 ve 3.12 de olur, 3.13 olmaz (bkz. `local_test/requirements.txt`).
3. **Repo:**

   ```powershell
   git clone https://github.com/hasancomert/webots-insans-g-re-.git
   cd webots-insans-g-re-
   git checkout claude/beautiful-hamilton-9b2dt8
   ```

4. **Sanal ortam ve paketler** (PowerShell'de, repo klasöründe):

   ```powershell
   py -3.10 -m venv $env:USERPROFILE\webots-venv
   & $env:USERPROFILE\webots-venv\Scripts\python.exe -m pip install -r local_test\requirements.txt
   ```

5. **Webots'a Python'u göster:** `Tools / Preferences / General / Python command` alanına `C:\Users\<kullanıcı-adın>\webots-venv\Scripts\python.exe` yaz. Varsayılan değer `python`'dur ve PATH'teki ilk Python'u seçer.
6. **Varsayılan maç:** `File / Open World` ile `worlds\wrestling.wbt` dosyasını aç ve simülasyonu başlat.
   - **Beklenen:** Kırmızı robot (participant, hareket dosyası `Backwards`) geri geri yürür ve arkasındaki kenardan düşer. 10 saniyelik geri sayımın sonunda konsolda `Red is KO. Blue wins!` yazar.
   - **Doğru Python seçildi mi?** Konsolda `participant: Starting controller: ...` satırında venv'deki `python.exe` yolu görünmeli.

## Linux bulut container'ı (2026-12-08'de kuruldu)

| Ne | Nerede / nasıl |
|---|---|
| Webots R2023b | `webots-R2023b-x86-64.tar.bz2`, `/opt/webots` altına açıldı |
| Eksik sistem kütüphaneleri | `apt-get install libegl1 libglu1-mesa libxkbcommon-x11-0 libxcb-xkb1 libxcb-util1 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xinput0 libxcb-xfixes0` |
| Python 3.10 sanal ortamı | `/opt/wrestling-venv` (`uv venv --python 3.10`); paketler `local_test/requirements.txt`'ten |
| Grafik | Xvfb ve Mesa llvmpipe (yazılımsal OpenGL 4.5, GPU yok) |

Görüntüsüz çalıştırmak için resmi runner'ın bayraklarını kullanıyoruz. PATH'in başında venv olmalı, çünkü Webots Linux'ta controller'ları `python3` komutuyla başlatıyor:

```bash
export WEBOTS_HOME=/opt/webots LANG=C.UTF-8 PATH=/opt/wrestling-venv/bin:$PATH
xvfb-run -a /opt/webots/webots --batch --minimize --mode=fast --no-rendering --stdout --stderr worlds/wrestling.wbt
```

**Ölçümler (2026-12-08):**

- World'ün yüklenmesi ~12 s sürdü.
- İki robotun da el salladığı (kamerasız) bir maçta, 180 s'lik maç ~102 s gerçek zamanda bitti. Yani simülasyon gerçek zamanın ≈1,8 katı hızında ilerledi.
- Varsayılan maç `Red is KO. Blue wins!` ile bitti.
- Kamera kullanan controller'larda hız düşecek: kamera görüntüsü yazılımla çiziliyor. Bunu Aşama 2'de ölçeceğim.

Not: Bu oturumda varsayılan hakem maç bitince Webots'u kapatmıyor; maç sonucunu çıktıdan okuyup Webots'u elle kapattım. Sonucu dosyaya yazıp kapanan hakem Aşama 2'de (`local_test/`) gelecek.
