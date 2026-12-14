# Kurulum

İki ortam kullanıyoruz (bkz. [tasarim.md](tasarim.md), "Kararlar"):

- **Linux bulut container'ı:** geliştirme ve toplu maçlar. Görüntüsüz çalışır ve resmi bayrakları kullanır.
- **Windows laptop:** doğrulama maçları ve video.

## Windows

1. **Webots R2023b:** <https://github.com/cyberbotics/webots/releases/download/R2023b/webots-R2023b_setup.exe> (~270 MB). Dosyayı çalıştırıp kurulumu tamamla. Windows SmartScreen uyarı verebilir; Webots belgesi bu durumu anlatıyor.
2. **Python 3.10.11 (64-bit), repo ve sanal ortam:** Aşağıdaki bloğu PowerShell'e tek seferde yapıştır.
   - Blok ne yapıyor:
     - Python 3.10 kurulu değilse python.org'dan 3.10.11'i indirir ve imzasını kontrol eder.
     - Python'u yalnızca senin kullanıcın için kurar; PATH'e ve `py` başlatıcısına dokunmaz.
     - Repoyu `C:\webots-ws\webots-insans-g-re-` altına klonlar; repo zaten varsa günceller.
     - `C:\webots-ws\venv` sanal ortamını oluşturur ve `local_test\requirements.txt`'teki paketleri kurar.
     - Sonunda venv'deki `python.exe`'nin yolunu panoya kopyalar.
   - Yolu boşluksuz ve Türkçe karaktersiz seçtik. Boşluklu bir yolun Webots'un "Python command" ayarında sorun çıkarıp çıkarmadığını doğrulamadım; riske girmemek için böyle yaptık.
   - Tekrar çalıştırmak güvenli: kurulu olanları atlar.
   - Windows Terminal çok satırlı yapıştırmada uyarı gösterebilir; "yine de yapıştır" de.

   ```powershell
   & {
     $ProgressPreference = 'SilentlyContinue'
     [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

     # Klasorler: bosluksuz ve Turkce karaktersiz bir yol (istersen $Base'i degistir)
     $Base   = 'C:\webots-ws'
     $Repo   = Join-Path $Base 'webots-insans-g-re-'
     $Venv   = Join-Path $Base 'venv'
     $Branch = 'claude/beautiful-hamilton-9b2dt8'
     $Url    = 'https://github.com/hasancomert/webots-insans-g-re-.git'

     function Find-Python310 {
       foreach ($root in 'HKCU:', 'HKLM:') {
         $key = "$root\Software\Python\PythonCore\3.10\InstallPath"
         if (Test-Path $key) {
           $props = Get-ItemProperty -Path $key
           $exe = $props.ExecutablePath
           if (-not $exe) { $exe = Join-Path $props.'(default)' 'python.exe' }
           if ($exe -and (Test-Path $exe)) { return $exe }
         }
       }
       return $null
     }

     # 1) Python 3.10.11 64-bit: yalnizca bu kullanici icin, PATH'e ve py baslaticisina dokunmadan
     $py = Find-Python310
     if (-not $py) {
       $installer = Join-Path $env:TEMP 'python-3.10.11-amd64.exe'
       Write-Host 'Python 3.10.11 indiriliyor...'
       Invoke-WebRequest -UseBasicParsing -ErrorAction Stop -OutFile $installer `
         -Uri 'https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe'
       if ((Get-AuthenticodeSignature $installer).Status -ne 'Valid') { throw 'Kurulum dosyasinin imzasi gecersiz; durduruldu.' }
       $target = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python310'
       Write-Host 'Python 3.10.11 kuruluyor (1-2 dk)...'
       $proc = Start-Process -FilePath $installer -Wait -PassThru -ErrorAction Stop -ArgumentList @(
         '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_launcher=0', 'Include_test=0', "TargetDir=`"$target`"")
       if ($proc.ExitCode -ne 0 -and $proc.ExitCode -ne 3010) { throw "Python kurulumu basarisiz (cikis kodu $($proc.ExitCode))." }
       $py = Find-Python310
       if (-not $py) { $py = Join-Path $target 'python.exe' }
     }
     $check = & $py -c "import sys, struct; print('%d.%d-%d' % (sys.version_info[0], sys.version_info[1], struct.calcsize('P') * 8))"
     if ($check -ne '3.10-64') { throw "Beklenen Python 3.10 64-bit, bulunan: '$check' ($py)" }
     Write-Host "Python: $py"

     # 2) Repo: yoksa klonla, varsa guncelle
     if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
       throw 'Git bulunamadi. Once "winget install --id Git.Git -e" calistir, PowerShell''i kapatip ac, bu blogu tekrar yapistir.'
     }
     New-Item -ItemType Directory -Force -Path $Base -ErrorAction Stop | Out-Null
     if (Test-Path (Join-Path $Repo '.git')) {
       git -C $Repo pull --ff-only
     } else {
       git clone -b $Branch $Url $Repo
     }
     if ($LASTEXITCODE -ne 0) { throw 'git komutu basarisiz oldu.' }

     # 3) Sanal ortam ve paketler (sabit surumler: local_test\requirements.txt)
     $VenvPy = Join-Path $Venv 'Scripts\python.exe'
     if (-not (Test-Path $VenvPy)) {
       & $py -m venv $Venv
       if ($LASTEXITCODE -ne 0) { throw 'venv olusturulamadi.' }
     }
     & $VenvPy -m pip install --disable-pip-version-check -r (Join-Path $Repo 'local_test\requirements.txt')
     if ($LASTEXITCODE -ne 0) { throw 'pip install basarisiz oldu.' }
     & $VenvPy -c "import sys, numpy, cv2, scipy, ahrs; print('Python', sys.version.split()[0], '| numpy', numpy.__version__, '| opencv', cv2.__version__, '| scipy', scipy.__version__)"
     if ($LASTEXITCODE -ne 0) { throw 'Paket kontrolu basarisiz.' }

     Set-Clipboard -Value $VenvPy
     Write-Host ''
     Write-Host "TAMAM. Repo: $Repo"
     Write-Host 'Webots: Tools > Preferences > General > Python command alanina yapistir (yol panoya kopyalandi):'
     Write-Host "  $VenvPy"
   }
   ```

3. **Webots'a Python'u göster:** `Tools / Preferences / General / Python command` alanına `C:\webots-ws\venv\Scripts\python.exe` yaz (blok bu yolu panoya kopyalar). Varsayılan değer `python`'dur ve PATH'teki ilk Python'u seçer.
4. **Varsayılan maç:** `File / Open World` ile `C:\webots-ws\webots-insans-g-re-\worlds\wrestling.wbt` dosyasını aç ve simülasyonu başlat.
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

Not: Varsayılan hakem maç bitince Webots'u kapatmıyor; yukarıdaki ölçümlerde sonucu çıktıdan okuyup Webots'u elle kapattım. Aşama 2'den beri maçlar `local_test/run_matches.py` ile koşuyor: sonucu dosyaya yazan ve Webots'u kapatan bir hakem kopyası kullanıyor. Kullanımı `local_test/README.md`'de.
