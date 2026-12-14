# Labirent Drone

Webots'ta bir Crazyflie drone'u [4], iç duvarlarını bilmediği 5×5'lik bir labirente bırakılır ve çıkışı kendisi bulur. Kavşaklarda hangi yola gireceğine bilgisayarda çalışan bir dil modeli (LLM, Ollama ile) karar verir ve gerekçesini ekrana yazar.

Çıkışı her durumda Trémaux algoritması garanti eder:

- LLM yalnızca Trémaux'nun izin verdiği yollar arasından seçer.
- Cevap 3 saniyede gelmezse ya da geçersizse o kararı Trémaux verir ve ekranda "YEDEK" yazar.

![Bitiş anı](docs/ekran_bitis.jpg)

*Klasik modda bitiş anı (geliştirme ortamında Webots ile alındı). Mavi şerit bir kez, kırmızı şerit iki kez geçilen koridordur.*

## Laptopta demo (Windows)

Önkoşul: Proje 1'de kurulan Webots R2023b ve `C:\webots-ws\venv` sanal ortamı (Python 3.10, numpy).

**1. Kodu al.**

```powershell
cd C:\webots-ws\webots-insans-g-re-
git fetch origin
git checkout main
git pull
```

Repo GitHub'da `webots-drone` adını aldı. Eski adres yönlendirildiği için yukarıdaki komutlar çalışır.

Not: Repo güreş yarışması şablonundan geldiği için `.github/workflows/trigger.yml` iş akışını içerir. `main`'e `controllers/` altında değişiklik içeren bir push, repoyu webots.cloud üzerinden güreş yarışmasına gönderir. Bu klasördeki (`labirent_drone/`) değişiklikler bunu tetiklemez.

**2. Ollama ve model.**

[ollama.com](https://ollama.com) adresinden Windows sürümünü kur ve uygulamayı aç. Sonra bir ya da iki model indir:

```powershell
ollama pull qwen2.5:3b
ollama pull llama3.2:3b
```

Bu model adlarını geliştirme ortamından doğrulayamadım, çünkü ollama.com'a erişim yoktu. `ollama pull` bir adı tanımazsa ollama.com'daki model listesinden başka küçük bir model seç.

**3. Hangi model? Hız testi.**

```powershell
cd C:\webots-ws\webots-insans-g-re-\labirent_drone
C:\webots-ws\venv\Scripts\python.exe tools\llm_hiz_testi.py qwen2.5:3b llama3.2:3b
```

Test, demo labirentindeki gerçek kavşak durumlarını controller'ın gönderdiği mesajın aynısıyla sorar. Her model için şunları yazar:

- medyan ve en kötü cevap süresi,
- geçerli cevap sayısı,
- örnek Türkçe gerekçeler.

Sonunda bir model önerir: bütün cevapları geçerli olan ve en kötü süresi 3 sn'nin altında kalanlar içinde en hızlısı.

**4. Demo.**

```powershell
cd C:\webots-ws\webots-insans-g-re-\labirent_drone
powershell -ExecutionPolicy Bypass -File .\demo.ps1 -Model qwen2.5:3b
```

`demo.ps1` sırayla şunları yapar:

1. Webots'u bulur.
2. Python'da numpy'yi denetler.
3. Ollama kapalıysa açmayı dener; model yüklü değilse indirir.
4. Modeli belleğe yükler.
5. Webots'u demo dünyasıyla gerçek zamanlı açar (`--mode=realtime` seçeneği [8]).

| Seçenek | Anlamı | Varsayılan |
| --- | --- | --- |
| `-Model` | Ollama model adı | `qwen2.5:3b` |
| `-Dunya` | `demo` (seed 121) ya da `yedek` (seed 123) | `demo` |
| `-Mod` | `llm`, `klasik` (yalnız Trémaux) ya da `sahte` (test modu) | `llm` |
| `-Sure` | LLM cevabı için süre sınırı (sn) | `3` |
| `-Webots` | `webotsw.exe` yolu (bulunamazsa) | kendisi arar |
| `-Python` | Webots'un kullandığı `python.exe` | `C:\webots-ws\venv\Scripts\python.exe` |

**Demo sırasında:**

- **3B görünümü büyüt.** Sahne ağacını ve metin düzenleyiciyi kapat. Yazıların konumu ve boyu 3B pencerenin oranı olarak verilir, bu yüzden pencere büyüdükçe yazılar da büyür [5].
- **Baştan oynatmak için:** File > Reload World. Bu komut dünyayı kayıtlı hâlinden yükler ve simülasyonu baştan başlatır [7].
- **Kaydetme sorusu:** Kapatırken dünyayı kaydetmek isteyip istemediğini sorarsa "Hayır" de. Böylece dosya değişmez.
- **Süre:** Demo dünyasında olası 8 yol var; uzunlukları 11–17 hamle ve her birinde 3 kavşak kararı var (bütün seçimler tek tek sayılarak hesaplandı). Geliştirme ortamındaki ölçümlerde uçuş, hamle başına yaklaşık 2,2 sn sürdü (15 hamle 37,6 sn). Buna göre 11–17 hamle yaklaşık 29–42 sn uçuş eder. Üç kavşak kararının düşünme süresi de eklenince çıkış yaklaşık 30–50 sn içinde bulunur.

## Bir şey ters giderse

| Ne görürsün | Ne oluyor, ne yapmalı |
| --- | --- |
| Betik "Ollama'ya ulaşılamadı" diyor | Ollama uygulamasını aç ve betiği yeniden çalıştır. Öyle de açılırsa demo klasik modda çalışır: ekranda "Klasik mod: Ollama'ya ulaşılamadı" yazar ve çıkış yine bulunur. |
| Ekranda uzun süre "Model hazırlanıyor (Ollama)…" | Model belleğe yükleniyor. Controller en çok 60 sn bekler, model yüklenmezse klasik moda geçer. |
| Kavşakta turuncu "YEDEK (Trémaux)" | LLM 3 sn içinde geçerli cevap vermedi, kararı Trémaux verdi. Sık oluyorsa daha küçük bir model dene ya da `-Sure 5` ver. |
| "Bu Python'da numpy yok" | `C:\webots-ws\venv\Scripts\python.exe -m pip install numpy` |
| "Webots bulunamadı" | Webots, Windows'ta kurulduğu klasörün altında `msys64\mingw64\bin` içindedir [8]. Yolu `-Webots "C:\...\Webots\msys64\mingw64\bin\webotsw.exe"` ile ver. |
| Drone kalkmıyor, Webots konsolunda Python hatası var | Webots > Tools > Preferences > Python command, venv'deki `python.exe` olmalı (Proje 1'deki ayar). |

## Ekranda ne var

**Sol üst:**

- mod ve model,
- o anki durum (hücre, "LLM düşünüyor… 0,8 sn", hareket),
- son kavşak kararı ve süresi; renk kararın kaynağını gösterir: mavi LLM, turuncu YEDEK, koyu gri Trémaux,
- LLM'in gerekçesi,
- seçenekler ve Trémaux'nun o kavşaktaki kuralı.

**Sağ üst:**

- süre (çıkışta durur),
- karar sayaçları (LLM, Yedek, Otomatik; klasik modda Trémaux ve Otomatik),
- hamle sayısı ve gezilen hücre sayısı.

**Zemin:**

- Sarı disk başlangıçtır, yeşil kapı ve zemin çıkıştır. Turuncu disk, drone'un o anki yeridir.
- Geçilen koridorlar boyanır: bir kez geçilen mavi, iki kez geçilen kırmızı. Bunlar Trémaux'nun işaretleridir.

**Sonda:** büyük yeşil "ÇIKIŞ BULUNDU" yazısı ve özet satırı (süre, hamle, LLM ve yedek kararları).

## Nasıl çalışıyor

Durum makinesi: KALKIŞ → ALGILA → (kavşaksa) DÜŞÜN → HAREKET → ALGILA … → çıkış → İNİŞ.

### Algı

Crazyflie modelinde dört yöne bakan mesafe sensörü var [4]. Drone hücre merkezine varınca bu dört sensörü dört adım boyunca okur ve ortalar. Ölçülen uzaklık, o tarafın hücre kenarına olan uzaklıktan yarım hücreden fazla büyükse o taraf açık sayılır. Bu eşik, drone'un o anki konumuna göre hesaplanır.

Webots'ta "generic" tipindeki mesafe sensörünün ışını, Solid düğümlerin bounding object'ine çarpar [6]. Bu yüzden her duvarın bir bounding object'i var.

### Trémaux

Wikipedia'daki kurallar [1]:

- Geçilen her giriş işaretlenir.
- Kavşakta ilk uyan kural seçer:
  1. Yalnız az önce geçilen giriş işaretliyse, işaretsiz girişlerden biri seçilir.
  2. Başka girişler işaretliyse ve geldiği giriş iki kez işaretli değilse geri dönülür.
  3. Yoksa en az işaretli girişlerden biri seçilir.

Algoritma, geçitleri iyi tanımlı her labirentte çalışır ama en kısa yolu garanti etmez [1].

Bizim eklediğimiz kural: bulunulan hücrede dış duvara açılan bir taraf varsa drone doğrudan çıkar.

### LLM kararı

- **LLM ne zaman sorulur?** Kurallar birden fazla girişe izin verdiğinde: "işaretsiz girişlerden biri" ya da "en az işaretlilerden biri". Tek seçenek varsa karar otomatiktir.
- **LLM'e giden bilgi:**
  - konum ve labirent boyu,
  - her seçenek için: komşu hücreye kaç kez gidildiği, sensörün o yönde gördüğü açık koridor uzunluğu, dış duvara kaç hücre kaldığı,
  - son dört hamle.
- **Cevap biçimi:** `{"gerekce": "...", "yon": "..."}`.
  - Ollama'nın `format` alanı bir JSON şeması alabilir [2]. Bu yüzden `yon` alanı şemada yalnız izinli seçeneklerle sınırlanır.
  - Cevap yine de denetlenir. Geçersiz ya da 3 sn'den geç gelen cevapta kararı Trémaux verir ("YEDEK").
- **Arka planda istek:** İstek ayrı bir thread'de gider. Drone düşünürken havada bekler, simülasyon durmaz.
- **Isınma:**
  - `demo.ps1`, modeli boş mesajlı bir istekle belleğe yükler. Ollama belgesine göre `messages` boşsa model belleğe yüklenir [2].
  - `keep_alive` 30 dk'ya ayarlanır (varsayılanı 5 dk [2]).
  - Controller da kalkışta modeli 1 token'lık bir istekle ısıtır.

### Uçuş

- Bitcraze'in hız ve irtifa PID kontrolcüsü değiştirilmeden kullanılır (MIT lisanslı) [3].
- Üstünde, hücre merkezine doğru hız komutu veren bir P-denetleyici var: kazanç 2,0, hız en çok 0,5 m/s.
- Drone hep doğuya bakar. Böylece sensörler doğrudan pusula yönlerine karşılık gelir.
- Kalkışta drone yerden kesilene kadar irtifa hedefi 0,3 m fazla tutulur. Bu olmadan PID'in integral terimi yavaş birikiyor ve drone 3,4 sn yerde bekliyordu.

### Ekran

Yazılar Webots Supervisor etiketleriyle (`setLabel`) çizilir. Zemindeki şeritler simülasyon sırasında dünyaya eklenen düğümlerdir.

Belge, etiket metninde yalnız 32–127 arası karakterleri öngörüyor [5]. R2023b'de Arial yazı tipiyle Türkçe harflerin düzgün çizildiğini ekran görüntüleriyle denedik.

## Modlar

| Mod | Kararları kim veriyor |
| --- | --- |
| `llm` (varsayılan) | Model. |
| `klasik` | Yalnız Trémaux: izinli ilk yön, kuzey-doğu-güney-batı sırasıyla. |
| `sahte` | Basit bir kural ve 0,8 sn yapay gecikme. **LLM değildir.** |

`sahte` modun kuralı şöyle: önce en az gezilen komşu seçilir; eşitlikte daha uzun açık koridor, o da eşitse dış duvara daha yakın taraf. Ekranın üstünde "Sahte LLM (test modu, gerçek model değil)" yazar. Bu mod yalnızca, GPU ve Ollama olmayan geliştirme ortamında test için var.

## Varsayımlar ve dürüstlük notları

- **Drone neyi biliyor?** Labirentin dış boyutunu (5×5), hücre boyunu (0,6 m), GPS konumunu ve kendi yönünü. İç duvarları bilmez, sensörleriyle bulur. Harita çıkarma (SLAM) ya da kamerayla görme yok.
- **LLM ne iddia ediyor?** Drone'u Trémaux'dan hızlı yapmak iddiasında değil. Görevi, kuralların eşit saydığı yollar arasında gerekçeli bir seçim yapmak. Sahte modla yapılan denemelerde yol bazen klasikten kısa, bazen uzun çıktı: seed 5'te 17'ye 37 hamle, seed 1'de 33'e 19 hamle.
- **Gerçek modelle deneme yapılmadı.** Geliştirme ortamında GPU ve Ollama yoktu, gerçek bir model çalıştırılmadı. LLM yolu iki şekilde denendi:
  - Ollama'nın `/api/chat` cevabını taklit eden küçük bir test sunucusuyla, Webots içinde uçtan uca. İki demo dünyasında da çıkış bulundu, hiç yedeğe düşülmedi.
  - Ollama kapalıyken. Controller klasik moda geçti ve çıkış bulundu.

  Gerçek modelle ilk deneme laptopta `llm_hiz_testi.py` ve `demo.ps1` ile yapılacak.
- **`demo.ps1` çalıştırılarak test edilmedi.** Geliştirme ortamında PowerShell yoktu, betik yalnızca statik olarak denetlendi. İlk çalıştırmada hata verirse betiğin yazdığı mesaja bakılmalı.
- **Model adları doğrulanmadı.** `qwen2.5:3b` ve `llama3.2:3b` adları geliştirme ortamından kontrol edilemedi.
- **Kamera açısı:** Kamera, zemin görüntünün tamamını kaplayacak şekilde ayarlı. Görüntüyü fareyle döndürürsen arka plan görünür ve yazılar okunması zor bir zemine düşebilir. Reload World kamerayı da geri getirir.

## Test sonuçları

Geliştirme ortamında (Linux, Webots R2023b):

- **Birim testleri:** 94 test, hepsi geçti. Repo kökünden: `python -m unittest discover -s labirent_drone/tests`
- **Kabul koşusu** (seed 1–10, klasik ve sahte mod, görüntüsüz): 20/20 çıkış bulundu.

  | Mod | Ortalama uçuş | Ortalama hamle |
  | --- | --- | --- |
  | klasik | 55,3 sn | 23,0 |
  | sahte | 52,6 sn | 21,8 |

  En kısa yolun ortalaması 14,2 hamle. Ayrıntılar: `sonuclar/kabul_seed1-10.csv`.

  `ucus_sn` sütunu düşünme süresini içermez. Hızlı modda sahte LLM'in 0,8 sn'lik gerçek bekleyişi simülasyonda onlarca saniyeye denk geliyor. Bu yüzden sahte modda `sure_sn` sütunu şişkin görünür.
- **Demo dünyaları** (uçuş süresi, düşünme hariç):

| Dünya | Mod | Hamle | Uçuş |
| --- | --- | --- | --- |
| demo (seed 121) | llm, Ollama kapalı → klasik | 15 | 37,6 sn |
| demo | sahte | 15 | 37,6 sn |
| demo | llm, test sunucusuyla | 15 | 37,6 sn |
| yedek (seed 123) | llm, Ollama kapalı → klasik | 18 | 44,2 sn |
| yedek | sahte | 16 | 39,8 sn |
| yedek | llm, test sunucusuyla | 18 | 44,2 sn |

## Dosyalar

```text
labirent_drone/
  demo.ps1                     laptopta tek komutla demo
  worlds/demo.wbt, yedek.wbt   demo dünyaları (seed 121 ve 123) ve yanlarındaki .wbproj ayarları
  controllers/labirent_drone/
    labirent_drone.py          Webots controller: durum makinesi, uçuş, ekran
    labirent.py                seed'den labirent üretimi (DFS ve döngü), en kısa yol
    tremaux.py                 Trémaux gezgini: işaretler, izinli seçenekler, kural
    karar.py                   LLM istemi, Ollama istemcisi, süre sınırlı karar, sahte LLM
    algi.py                    sensör okumasından açık yönler ve LLM'e giden durum
    ucus.py                    hedefe hız, gövde dönüşümü, varış denetimi
    ekran.py                   etiketler ve zemin şeritleri
    ayarlar.py                 argüman ve ortam değişkeni okuma
    pid_controller.py          Bitcraze PID kontrolcüsü (MIT, değiştirilmedi)
  tools/
    dunya_uret.py              seed'den .wbt dünyası üretir
    llm_hiz_testi.py           Ollama modellerinin karar hızını ölçer
    toplu_kosu.py              çok sayıda seed'i görüntüsüz koşar, CSV yazar (Linux)
  tests/                       birim testleri
  sonuclar/                    kabul koşusunun CSV'si
  docs/tasarim.md              tasarım notu
```

## Ayarlar (ortam değişkenleri)

Ortam değişkeni, dünyadaki `controllerArgs` ayarından önce gelir. `demo.ps1` ilk dördünü kendisi ayarlar.

| Değişken | Anlamı | Varsayılan |
| --- | --- | --- |
| `LABIRENT_MOD` | `llm`, `klasik` ya da `sahte` | `llm` |
| `LABIRENT_MODEL` | Ollama model adı | `qwen2.5:3b` |
| `LABIRENT_OLLAMA` | Ollama adresi | `http://127.0.0.1:11434` |
| `LABIRENT_SURE` | LLM cevabı için süre sınırı (sn) | `3` |
| `LABIRENT_ZAMAN` | Uçuş süresi sınırı (sn, düşünme hariç) | `240` |
| `LABIRENT_SONUC` | Sonucun yazılacağı JSON dosyası | yok |
| `LABIRENT_CIK` | `1` ise bitince Webots'u kapatır | yok |
| `LABIRENT_EKRAN` | Ekran görüntülerinin kaydedileceği klasör | yok |

## Geliştirme ortamında (Linux)

```bash
# seed'den yeni bir dünya üret
python tools/dunya_uret.py --seed 7 --cikti worlds/labirent_s7.wbt

# görüntüsüz toplu koşu (xvfb-run ile)
python tools/toplu_kosu.py --seedler 1-10 --modlar klasik,sahte --paralel 2 --cikti sonuc.csv
```

## Kaynaklar

1. Wikipedia, "Maze-solving algorithm", Trémaux's algorithm bölümü: <https://en.wikipedia.org/wiki/Maze-solving_algorithm>
2. Ollama API belgesi (`/api/chat`, `format`, `keep_alive`, boş mesajla model yükleme): <https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md>
3. Webots R2023b, Bitcraze Crazyflie PID kontrolcüsü (MIT): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects/robots/bitcraze/crazyflie/controllers/crazyflie_py_wallfollowing/pid_controller.py>
4. Webots R2023b, Crazyflie PROTO: <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects/robots/bitcraze/crazyflie/protos/Crazyflie.proto>
5. Webots R2023b, Supervisor belgesi (`wb_supervisor_set_label`): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/supervisor.md>
6. Webots R2023b, DistanceSensor belgesi: <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/distancesensor.md>
7. Webots R2023b, "The User Interface" (Reload World): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/the-user-interface.md>
8. Webots R2023b, "Starting Webots" (`--mode` seçeneği, Windows'ta `msys64\mingw64\bin`): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/starting-webots.md>
