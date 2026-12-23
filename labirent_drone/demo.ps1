#Requires -Version 5.1
<#
.SYNOPSIS
    Labirent drone demosunu açar.

.DESCRIPTION
    1. Webots'un controller için kullandığı Python'u ve numpy'yi denetler.
    2. Ollama'nın çalıştığını denetler (kapalıysa 'ollama serve' ile açmayı dener),
       model yoksa indirir ve modeli belleğe yükler. Böylece ilk hücre kararı yavaş gelmez.
    3. Ayarları ortam değişkenleriyle controller'a geçirir ve Webots'u demo dünyasıyla
       gerçek zamanlı açar.
    Ollama'ya ulaşılamazsa demo yine açılır: kararları Trémaux verir ve ekranın sol
    üstünde "Klasik mod: Ollama'ya ulaşılamadı" yazar.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\demo.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\demo.ps1 -Model llama3.2:3b -Dunya yedek
#>
[CmdletBinding()]
param(
    # Ollama model adı (tools\llm_hiz_testi.py'nin önerdiği model)
    [string]$Model = 'qwen2.5:3b',

    # demo: seed 121, yedek: seed 123 (ikisi de 5x5)
    [ValidateSet('demo', 'yedek')]
    [string]$Dunya = 'demo',

    # llm: kararları model verir; tamamen gezilmiş kollar sorulmaz; çıkmazdan dönüş, tek yön kalınca gitme,
    #      çıkışa çıkma ve modelin seçtiği yere giden yol otomatik
    # llm-kisitli: eski sürüm, model yalnız Trémaux'nun bıraktığı yönlerden seçer
    # klasik: yalnız Trémaux; sahte: test modu (elle yazılmış kural, gerçek model değil)
    [ValidateSet('llm', 'llm-kisitli', 'klasik', 'sahte')]
    [string]$Mod = 'llm',

    # LLM cevabı için süre sınırı (sn); aşılırsa güvenlik katmanı seçer ve ekranda "YEDEK" yazar
    [ValidateRange(0.5, 60.0)]
    [double]$Sure = 10,

    # Ollama'nın kullanacağı CPU iş parçacığı sayısı. 0: fiziksel çekirdek sayısının bir eksiği
    # (Webots'a bir çekirdek kalsın; model bütün çekirdekleri isterse karar çok yavaşlıyordu)
    [ValidateRange(0, 256)]
    [int]$Cekirdek = 0,

    # Modelden yönün yanında kısa bir Türkçe gerekçe de iste (kararı yavaşlatır)
    [switch]$Gerekce,

    # Webots'un controller'ı çalıştırdığı Python (Webots > Tools > Preferences > Python command)
    [string]$Python = 'C:\webots-ws\venv\Scripts\python.exe',

    # Boş bırakılırsa olağan kurulum yerlerinde aranır
    [string]$Webots = '',

    [string]$Ollama = 'http://127.0.0.1:11434'
)

$ErrorActionPreference = 'Stop'

function Yaz([string]$Metin, [string]$Renk = 'Gray') {
    Write-Host $Metin -ForegroundColor $Renk
}

function Bul-Webots {
    if ($Webots) {
        if (Test-Path -LiteralPath $Webots) { return $Webots }
        throw "Webots bulunamadı: $Webots"
    }
    # Aday Webots klasörleri: iki varsayılan kurulum yeri, sonra kurulum programının
    # kayıt defterine yazdığı klasör (Webots başka bir klasöre kurulduysa, ör. C:\Webots).
    $klasorler = @()
    if ($env:ProgramFiles) { $klasorler += (Join-Path $env:ProgramFiles 'Webots') }
    if ($env:LOCALAPPDATA) { $klasorler += (Join-Path $env:LOCALAPPDATA 'Programs\Webots') }
    $kayitlar = @('HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
                  'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
                  'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*')
    # Birden çok sürüm kuruluysa önce R2023b (dünyalar bu sürüm için)
    try {
        $klasorler += @(Get-ItemProperty -Path $kayitlar -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -like 'Webots*' -and $_.InstallLocation } |
            Sort-Object { $_.DisplayName -ne 'Webots R2023b' } |
            ForEach-Object { "$($_.InstallLocation)".Trim().Trim('"') })
    } catch { }
    foreach ($klasor in $klasorler) {
        foreach ($ad in 'webotsw.exe', 'webots.exe') {
            # Join-Path yerine Combine: kayıttaki klasör artık olmayan bir sürücüdeyse hata vermez
            try { $yol = [System.IO.Path]::Combine($klasor, 'msys64\mingw64\bin', $ad) } catch { continue }
            if (Test-Path -LiteralPath $yol) { return $yol }
        }
    }
    $komut = Get-Command -Name webotsw, webots -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($komut) { return $komut.Source }
    throw "Webots bulunamadı. Yolunu verin: -Webots 'C:\...\Webots\msys64\mingw64\bin\webotsw.exe'"
}

function Denetle-Python {
    $py = $Python
    if (-not (Test-Path -LiteralPath $py)) {
        $komut = Get-Command -Name python -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if (-not $komut) {
            throw "Python bulunamadı: $Python. -Python ile Webots'un kullandığı python.exe'yi verin."
        }
        $py = $komut.Source
        Yaz "Uyarı: $Python yok; PATH'teki Python denetleniyor: $py" Yellow
    }
    & $py -c "import sys, numpy; print('Python', sys.version.split()[0], '| numpy', numpy.__version__)" | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Bu Python'da numpy yok. Kurmak için: & '$py' -m pip install numpy"
    }
    return $py
}

function Oku-OllamaListesi {
    try {
        return Invoke-RestMethod -Uri "$Ollama/api/tags" -UseBasicParsing -TimeoutSec 5
    } catch {
        return $null
    }
}

function Bul-Cekirdek {
    if ($Cekirdek -gt 0) { return $Cekirdek }
    $fiziksel = $null
    try {
        $fiziksel = (Get-CimInstance -ClassName Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum
    } catch { }
    if (-not $fiziksel) { $fiziksel = [Environment]::ProcessorCount }  # mantıksal işlemci sayısı
    return [Math]::Max(1, [int]$fiziksel - 1)
}

function Hazirla-Ollama([int]$IsParcacigi) {
    $ollamaExe = Get-Command -Name ollama -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $liste = Oku-OllamaListesi
    if ((-not $liste) -and $ollamaExe) {
        Yaz "Ollama kapalı görünüyor; 'ollama serve' arka planda başlatılıyor..." Yellow
        Start-Process -FilePath $ollamaExe.Source -ArgumentList 'serve' -WindowStyle Hidden
        for ($i = 0; ($i -lt 20) -and (-not $liste); $i++) {
            Start-Sleep -Seconds 1
            $liste = Oku-OllamaListesi
        }
    }
    if (-not $liste) {
        Yaz "Ollama'ya ulaşılamadı ($Ollama). Demo yine açılacak ama kararları Trémaux verecek." Red
        Yaz 'Düzeltmek için Ollama uygulamasını açıp bu betiği yeniden çalıştırın.' Red
        return
    }

    $adlar = @($liste.models | ForEach-Object { $_.name; $_.model })
    $aranan = if ($Model.Contains(':')) { $Model } else { "${Model}:latest" }
    if ($adlar -notcontains $aranan) {
        if ($ollamaExe) {
            Yaz "Model indiriliyor: $Model (ilk seferde birkaç dakika sürebilir)..." Yellow
            & $ollamaExe.Source pull $Model | Out-Host
            if ($LASTEXITCODE -ne 0) {
                Yaz "Model indirilemedi: '$Model'. Adı doğru mu? (ollama list ile yüklü modellere bakın)" Red
            }
        } else {
            Yaz "Model '$Model' Ollama listesinde yok ve 'ollama' komutu bulunamadı." Red
        }
    }

    Yaz "Model belleğe yükleniyor: $Model" Gray
    # controller aynı num_thread ile soracak; farklı olsaydı Ollama modeli yeniden yüklerdi
    $govde = '{"model": "' + $Model + '", "messages": [], "stream": false, "keep_alive": "30m", ' +
        '"options": {"num_thread": ' + $IsParcacigi + '}}'
    $t0 = Get-Date
    try {
        Invoke-RestMethod -Uri "$Ollama/api/chat" -Method Post -UseBasicParsing -TimeoutSec 180 `
            -ContentType 'application/json; charset=utf-8' `
            -Body ([System.Text.Encoding]::UTF8.GetBytes($govde)) | Out-Null
        Yaz ('Model hazır ({0:N1} sn).' -f ((Get-Date) - $t0).TotalSeconds) Green
    } catch {
        Yaz "Model yüklenemedi: $($_.Exception.Message)" Red
        Yaz 'Demo yine açılacak; kararları Trémaux verir ve ekranda "Klasik mod" yazar.' Red
    }
}

# --- ana akış -----------------------------------------------------------------
$dunyaYolu = Join-Path $PSScriptRoot (Join-Path 'worlds' "$Dunya.wbt")
if (-not (Test-Path -LiteralPath $dunyaYolu)) { throw "Dünya dosyası bulunamadı: $dunyaYolu" }

Yaz '== Labirent drone demosu ==' Cyan
$webotsYolu = Bul-Webots
Yaz "Webots: $webotsYolu"
$py = Denetle-Python
# Python command ayarı yalnız "python" ise Webots bu klasördeki python'u bulsun
$env:Path = (Split-Path -Parent $py) + [System.IO.Path]::PathSeparator + $env:Path

$isParcacigi = Bul-Cekirdek
if ($Mod -in 'llm', 'llm-kisitli') {
    Yaz "Ollama iş parçacığı: $isParcacigi (değiştirmek için -Cekirdek N)" Gray
    Hazirla-Ollama $isParcacigi
} else {
    Yaz "Mod: $Mod (Ollama kullanılmıyor)" Yellow
}

# Controller ayarları ortam değişkenlerinden okur (dünyadaki controllerArgs'tan önce gelir)
$env:LABIRENT_MOD = $Mod
$env:LABIRENT_MODEL = $Model
$env:LABIRENT_SURE = $Sure.ToString([System.Globalization.CultureInfo]::InvariantCulture)
$env:LABIRENT_OLLAMA = $Ollama
$env:LABIRENT_CEKIRDEK = "$isParcacigi"
if ($Gerekce) { $env:LABIRENT_GEREKCE = '1' } else { Remove-Item -Path Env:\LABIRENT_GEREKCE -ErrorAction SilentlyContinue }
foreach ($ad in 'LABIRENT_CIK', 'LABIRENT_EKRAN', 'LABIRENT_SONUC', 'LABIRENT_ZAMAN', 'LABIRENT_DURAKLAT') {
    Remove-Item -Path "Env:\$ad" -ErrorAction SilentlyContinue
}

# Webots R2023b kendi libssl-3-x64.dll'ini getirmiyor; Qt bu dosyayı PATH'te arıyor. Başka bir
# programın (ör. MySQL Shell) OpenSSL DLL'i PATH'teyse onu yüklüyor ve "giriş noktası
# bulunamadı" hatası çıkıyor. O klasörler yalnız buradan açılan Webots için PATH'ten çıkarılır;
# o zaman Qt Windows'un kendi TLS'ini (Schannel) kullanır. Sistem PATH'i değişmez.
$yollar = @()
foreach ($klasor in ($env:Path -split [System.IO.Path]::PathSeparator)) {
    if (-not $klasor) { continue }
    $openssl = $false
    try {
        $openssl = (Test-Path -LiteralPath ([System.IO.Path]::Combine($klasor, 'libssl-3-x64.dll'))) -or
                   (Test-Path -LiteralPath ([System.IO.Path]::Combine($klasor, 'libcrypto-3-x64.dll')))
    } catch { }
    if ($openssl) {
        Yaz "PATH'ten çıkarıldı (başka bir programın OpenSSL DLL'i var): $klasor" Yellow
    } else {
        $yollar += $klasor
    }
}
$env:Path = $yollar -join [System.IO.Path]::PathSeparator

Yaz "Webots açılıyor: $Dunya dünyası, mod $Mod, model $Model, süre sınırı $($env:LABIRENT_SURE) sn" Green
# Webots belgesi webots.exe'nin kendi klasöründen çalıştırılmasını istiyor; webotsw.exe arka planda açılır
Start-Process -FilePath $webotsYolu -WorkingDirectory (Split-Path -Parent $webotsYolu) `
    -ArgumentList @('--mode=realtime', ('"' + $dunyaYolu + '"'))
Yaz 'İpuçları:' Cyan
Yaz '  - 3B görünümü büyütün: sahne ağacını ve metin düzenleyiciyi kapatın ya da pencereyi tam ekran yapın.'
Yaz '  - Demoyu baştan oynatmak için: File > Reload World (dünyayı kayıtlı hâlinden yükler, baştan başlatır).'
Yaz '  - Kapatırken dünyayı kaydetmek isteyip istemediğinizi sorarsa: Hayır (dosya değişmesin).'
