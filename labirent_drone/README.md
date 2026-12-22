# Labirent Drone

Webots'ta bir Crazyflie drone'u [4], iç duvarlarını bilmediği 5×5'lik bir labirente bırakılır ve çıkışı arar. İki ya da daha çok açık yönü olan her hücrede hangi yöne gideceğine, bilgisayarda Ollama ile çalışan bir dil modeli (LLM) karar verir. Seçeneklere geldiği yön de dahildir.

Kurallar yalnız güvenlik için var. Aşağıdaki durumların dışında kararı hep model verir:

- Duvarlar modele hiç sunulmaz.
- Cevap geçersizse ya da süre sınırında gelmezse o hamleyi güvenlik katmanı seçer.
- Drone aynı kapalı yolu üst üste iki kez gidiyorsa (2, 4 ya da 6 hamlelik döngü) bir sonraki hamleyi güvenlik katmanı seçer.
- 2·n² hamlelik bütçe (5×5'te 50) dolarsa çıkışa kadar güvenlik katmanı sürer.

![Demo dünyasında modelin ilk kararı](docs/ekran_llm.jpg)

*Demo dünyası, `qwen2.5:3b`, etiketli istemle Webots koşusundan ekran görüntüsü (geliştirme ortamında, GPU'suz). Mavi satır modelin kararı ve süresi. Altındaki satır, seçilen yönün istemdeki etiketi: YENİ, yani hiç gidilmemiş hücre. Drone'u turuncu halka gösterir; altındaki gri disk zemindeki yeridir.*

## Son sürüm: etiketli istem ve yeni görünüm

İlk gerçek model ölçümlerinde tam yetkili 3B model 10 labirentin hiçbirinde 50 hamlede çıkamadı. Model istemdeki sayıları (kaç kez gidildi, koridor kaç metre) karşılaştıramıyor, çoğunlukla listedeki ilk yönü alıyordu. Bu sürümde istem değişti:

- Her yön, drone'un gezdiği hücrelerden çıkan bir etiketle sunuluyor: **ÇIKIŞ**; **YENİ** (hiç gidilmemiş hücre); **GEZİLDİ** (gidildi ama o yolun ötesinde keşfedilmemiş yer var); **GEREKSİZ** (o tarafta keşfedilecek yer kalmadı). Etiketleri kod buluyor: bilinen harita üzerinde genişlik öncelikli arama (`guvenlik.yon_bilgisi`).
- Model önce gitmek istediği yerin etiketini (`hedef`), sonra yönü yazıyor.
- Koridor uzunluğu, geçit sayısı, dış duvara uzaklık ve son hamleler istemden çıktı.
- Hiçbir yön elenmiyor; model GEREKSİZ bir yönü de seçebiliyor. Kararı yine model veriyor.
- Döngü koruması 2, 4 ve 6 hamlelik kapalı tekrarları yakalıyor. Önceden yalnız 2 hamlelik gidip gelmeyi yakalıyordu.

| 2B değerlendirme, 10 labirent (seed 1–10) | Çıkış | 50 hamle dolmadan çıktı | Ort. hamle | En kısa yolun katı | Güvenlik katmanı hamlesi (toplam) |
| --- | --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 10/10 | 10/10 | 23,0 | 1,71 | – |
| `llm`, eski istem | 10/10 | 0/10 | 64,6 | 5,00 | 226 |
| `llm`, etiketli istem | 10/10 | 9/10 | 29,2 | 2,15 | 20 |

Webots'ta, etiketli istemle: demo dünyası 17 hamle (en kısa yol 11; eski istemle 55), yedek dünya 22 hamle (en kısa yol 12; eski istemle 44). İki dünyada da hamle dizisi 2B değerlendirmedekiyle harfi harfine aynı.

Model ortalamada hâlâ Trémaux'dan kötü (29,2'ye 23,0 hamle). 10 labirentin 5'inde Trémaux kadar ya da ondan az hamle yaptı. Zayıf noktası, birden çok GEZİLDİ yön varken hamle sayılarını karşılaştırmaması: seed 3'te üç hücre arasında gidip geldi ve bütçe doldu. Zekânın bir kısmı etiketleri hesaplayan kodda; bunu [Varsayımlar](#varsayımlar-ve-dürüstlük-notları) bölümünde açıkça yazdık. Ayrıntılar: [Etiketli istem](#etiketli-istem-2b-10-labirent).

Görünüm de değişti. Uzun gölgeler kalktı: ana ışık neredeyse tepeden geliyor ve gölge kameradan uzağa düşüyor. Labirentin tabanı ve hücre çizgileri eklendi, duvarların üstüne açık renk başlık kondu. Drone'un etrafına turuncu bir halka eklendi. Halka, taban ve çizgiler yalnız görsel: fizik ve sensörler onları görmez.

## Geri bildirimden sonra yapılanlar

| Geri bildirim | Ne yapıldı | Kanıt |
| --- | --- | --- |
| Gerçek LLM ile tek bir koşu yok. | Ollama ve `qwen2.5:3b` ile hem 2B değerlendirmede (10 labirent) hem Webots'ta koşuldu. `qwen2.5:7b` ile kısa bir karşılaştırma yapıldı. Her kararın istemi, modelin ham cevabı ve süresi kayıtlı. | [Sonuçlar](#sonuçlar-gerçek-model), `sonuclar/` |
| Trémaux yönleri eliyor, LLM yalnız eşit kalanlar arasından seçiyor; çıkış LLM'siz de garanti. | `llm` modunda her hücrede bütün açık yönler soruluyor. Trémaux yalnız hafıza tutuyor: ziyaret ve geçiş sayıları. Çıkış garantisini artık yalnız güvenlik katmanı veriyor. Eski davranış karşılaştırma için `llm-kisitli` adıyla duruyor. | `pilot.py`, `guvenlik.py` |
| Demo labirentinde 15 hamlenin 12'si otomatik, LLM'e yalnız 3 kavşak kalıyor. | İki ya da daha çok açık yönü olan her hücrede model soruluyor; otomatik olan yalnız çıkmaz sokaktan dönüş. Etiketli istemle Webots demo koşusunda 17 hamlenin 13'ünü model verdi, 1'ini güvenlik katmanı; 3'ü otomatikti (çıkmazdan dönüş). | [Webots](#webots-demo-dünyaları-gerçek-model) |
| İzinli yönleri Trémaux'ya değil modele bırakıp farkı ölçün. | Aynı 10 labirentte dört mod karşılaştırıldı: `klasik`, `llm-kisitli`, `llm`, `sahte`. | [Sonuçlar](#sonuçlar-gerçek-model) |
| "sahte" mod elle yazılmış sezgisel kural. | Mod duruyor ama yalnız Ollama'sız test için. Tablolarda gerçek modelden ayrı satırda ve "LLM değil" diye işaretli. Ekranda da "Sahte LLM (test modu, gerçek model değil)" yazıyor. | [Modlar](#modlar) |
| Ana README, yarışma şablonunun metni. | Kökteki README artık projeyi anlatıyor. Şablon metni `README_yarisma.md` dosyasına taşındı. | `../README.md` |
| 13 commit'in hepsi "Claude" adına, öğrenci adı yok. | Geçmiş commit'ler yeniden yazılmadı. Kök README'de ekip üyeleri ve kodun Claude Code oturumlarında yazıldığı belirtildi. | `../README.md` |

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

**2. Ollama ve model.**

- Ollama'nın Windows sürümünü <https://ollama.com/download/windows> adresinden kur ve uygulamayı aç [10].
- Modeli indir. `qwen2.5:3b` yaklaşık 1,9 GB [9]:

```powershell
ollama pull qwen2.5:3b
```

**3. Hız testi.**

```powershell
cd C:\webots-ws\webots-insans-g-re-\labirent_drone
C:\webots-ws\venv\Scripts\python.exe tools\llm_hiz_testi.py qwen2.5:3b
```

Test, demo labirentinden alınmış hücre durumlarını controller'ın gönderdiği istemin aynısıyla sorar. Her model için medyan ve en kötü cevap süresini ve geçerli cevap sayısını yazar. Sonunda bir model önerir: bütün cevapları geçerli olan ve en kötü süresi süre sınırının (10 sn) altında kalanlar içinde en hızlısı.

**4. Demo.**

```powershell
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
| `-Mod` | `llm`, `llm-kisitli`, `klasik` ya da `sahte` ([Modlar](#modlar)) | `llm` |
| `-Sure` | LLM cevabı için süre sınırı (sn) | `10` |
| `-Cekirdek` | Ollama'nın kullanacağı CPU iş parçacığı sayısı. `0`, fiziksel çekirdek sayısının bir eksiği demek. | `0` |
| `-Gerekce` | Modelden yönün yanında kısa bir Türkçe gerekçe de ister (kararı yavaşlatır) | kapalı |
| `-Webots` | `webotsw.exe` yolu (bulunamazsa) | kendisi arar |
| `-Python` | Webots'un kullandığı `python.exe` | `C:\webots-ws\venv\Scripts\python.exe` |

**Demo sırasında:**

- **3B görünümü büyüt.** Sahne ağacını ve metin düzenleyiciyi kapat. Yazıların konumu ve boyu 3B pencerenin oranı olarak verilir, bu yüzden pencere büyüdükçe yazılar da büyür [5].
- **Baştan oynatmak için:** File > Reload World. Bu komut dünyayı kayıtlı hâlinden yükler ve simülasyonu baştan başlatır [7].
- **Kaydetme sorusu:** Kapatırken dünyayı kaydetmek isteyip istemediğini sorarsa "Hayır" de. Böylece dosya değişmez.
- **Süre:** Hamle sayısı modelin kararlarına bağlı. Uçuş, kalkış ve iniş dahil hamle başına 2,3–2,6 sn sürüyor. Karar süresi buna eklenir. Ölçtüğümüz koşular [Sonuçlar](#sonuçlar-gerçek-model) bölümünde.

## Bir şey ters giderse

| Ne görürsün | Ne oluyor, ne yapmalı |
| --- | --- |
| Betik "Ollama'ya ulaşılamadı" diyor | Ollama uygulamasını aç ve betiği yeniden çalıştır. Demo Ollama'sız açılırsa klasik modda çalışır: ekranda "Klasik mod: Ollama'ya ulaşılamadı" yazar ve çıkış yine bulunur. |
| Ekranda uzun süre "Model hazırlanıyor (Ollama)…" | Model belleğe yükleniyor. Controller en çok 180 sn bekler. Model yüklenmezse klasik moda geçer. |
| Sık sık turuncu "YEDEK (güvenlik katmanı)" | Model süre sınırında cevap vermedi. Önce hız testine bak. Hız testi hızlıysa ama Webots açıkken kararlar yavaşsa `-Cekirdek` değerini düşür (ör. `-Cekirdek 2`). Ayrıntı: [CPU paylaşımı](#cpu-paylaşımı-webots-ve-ollama). |
| Turuncu "GÜVENLİK KATMANI · iki hücre arasında gidip geliyor" ya da "aynı 4 (6) hamlelik döngüyü tekrarlıyor" | Drone aynı kapalı yolu üst üste iki kez gitti. Bir hamleyi güvenlik katmanı verdi, sonraki karar yine modelin. Etiketli istemle 2B değerlendirmede 10 labirentte toplam 10 kez oldu ([Sonuçlar](#sonuçlar-gerçek-model)). |
| Drone aynı birkaç hücre arasında uzun süre dolaşıyor | Model, döngü korumasının yakalamadığı bir yol izliyor (ör. üç hücre arasında, her seferinde biraz farklı). 50 hamle dolunca güvenlik katmanı çıkışa götürür. Etiketli istemle 10 labirentin 1'inde oldu (seed 3). |
| "Bu Python'da numpy yok" | `C:\webots-ws\venv\Scripts\python.exe -m pip install numpy` |
| Webots açılırken "Giriş Noktası Bulunamadı … libssl-3-x64.dll" penceresi | Başka bir programın (ör. MySQL Shell) OpenSSL DLL'i PATH'te. Webots kendi `libssl-3-x64.dll`'ini getirmediği için onu yüklemeye çalışıyor. `demo.ps1` bu klasörleri yalnız kendi açtığı Webots için PATH'ten çıkarır. Pencere yine çıkarsa "Tamam" de; laptoptaki denemede Webots bundan sonra normal çalıştı. |
| "Webots bulunamadı" | Betik Webots'u iki varsayılan kurulum klasöründe (`C:\Program Files\Webots`, `%LOCALAPPDATA%\Programs\Webots`), kurulum programının kayıt defterine yazdığı klasörde ve PATH'te arar. `webotsw.exe`, kurulum klasörünün altında `msys64\mingw64\bin` içindedir [8]. Bulunamazsa yolu ver, ör. `-Webots "C:\Webots\msys64\mingw64\bin\webotsw.exe"`. |
| Drone kalkmıyor, Webots konsolunda Python hatası var | Webots > Tools > Preferences > Python command, venv'deki `python.exe` olmalı (Proje 1'deki ayar). |

## Ekranda ne var

**Sol üst:**

- Mod ve model, ör. "LLM her hücrede karar veriyor · model: qwen2.5:3b".
- O anki durum: hücre, "LLM düşünüyor… 2,4 sn", hareket.
- Son karar ve süresi. Renk kararın kaynağını gösterir: mavi LLM (`sahte` modda "Sahte LLM"), turuncu YEDEK ya da GÜVENLİK KATMANI, koyu gri Trémaux.
- Kararın altında seçilen yönün istemdeki etiketi ve bilgisi yazar, ör. "Gördüğü: YENİ · hiç gidilmedi" ya da "Gördüğü: GEZİLDİ · 1 kez gidildi · yeni yere 2 hamle". `-Gerekce` açıksa modelin kendi gerekçesi tırnak içinde yazar.
- Seçenekler, yani modele sorulan yönler.

**Sağ üst:**

- süre (çıkışta durur),
- karar sayaçları: LLM, Yedek, Otomatik (`sahte` modda LLM yerine Sahte; `klasik` modda Trémaux ve Otomatik),
- hamle sayısı ve gezilen hücre sayısı,
- güvenlik katmanı hamle verdiyse turuncu "Güvenlik katmanı N".

**Zemin:**

- Açık renk taban ve ince çizgiler labirentin hücreleridir. Sarı disk başlangıç, yeşil kapı ve zemin çıkıştır.
- Drone'un etrafındaki turuncu halka, küçük drone'u uzaktan seçmek içindir. Zemindeki gri disk drone'un altındaki noktadır. İkisi de yalnız görseldir, sensörler görmez.
- Geçilen koridorlar boyanır: bir kez geçilen mavi, iki kez geçilen kırmızı.

**Sonda:** büyük yeşil "ÇIKIŞ BULUNDU" yazısı ve özet satırı (süre, hamle, LLM, yedek ve güvenlik kararları).

## Nasıl çalışıyor

Durum makinesi: KALKIŞ → ALGILA → (en az iki açık yön varsa) DÜŞÜN → HAREKET → ALGILA … → çıkış → İNİŞ.

### Modlar

| Mod | Kim karar veriyor | Model ne zaman sorulur, seçenekler ne |
| --- | --- | --- |
| `llm` (varsayılan) | LLM; kurallar yalnız güvenlik için | En az iki açık yönü olan her hücrede. Seçenekler bütün açık yönler, geldiği yön dahil. Tek açık yön varsa (çıkmaz) drone sormadan döner. |
| `llm-kisitli` | LLM, Trémaux'nun izin verdiği yönler arasından | Yalnız Trémaux birden fazla yöne izin verdiğinde. Geri bildirimdeki eski davranış; karşılaştırma için duruyor. |
| `klasik` | Trémaux | Hiç sorulmaz. Birden fazla izinli yön varsa sıradaki ilki seçilir (kuzey, doğu, güney, batı). |
| `sahte` | Elle yazılmış bir kural. **LLM değildir.** | `llm` ile aynı akış. Yalnız Ollama'sız test içindir. |

`sahte` modun kuralı seçenekleri şu sırayla karşılaştırır: çıkış; komşuya en az gidilmiş olan (hiç gidilmemiş önce); en az geçilen geçit; geldiği yön olmayan; uzun koridor; dış duvara yakın taraf; sonra sabit tohumlu rastgele seçim. Ekranın üstünde "Sahte LLM (test modu, gerçek model değil)" yazar.

Webots'tan bağımsız karar kodu `pilot.py` içinde. Controller ve 2B değerlendirme aracı aynı kodu kullanır.

### Güvenlik katmanı

`guvenlik.py`, bilinen geçitler üzerinde genişlik öncelikli arama yapar. Önce bilinen bir çıkış kapısını, yoksa en yakın keşfedilmemiş kapıyı arar. Sonra drone'un oraya giden ilk adımını döndürür. Bu katman yalnız dört durumda devreye girer:

| Durum | Ekranda |
| --- | --- |
| Model süre sınırında (varsayılan 10 sn) cevap vermedi ya da cevap geçersiz | turuncu "YEDEK (güvenlik katmanı)" |
| Son hamleler aynı kapalı yolu üst üste iki kez tekrarlıyor: 2 hamle (K, G, K, G), 4 hamle (bir kareyi iki kez dönmek) ya da 6 hamle | turuncu "GÜVENLİK KATMANI" |
| Hamle sayısı bütçeyi (2·n²) doldurdu; çıkışa kadar model sorulmaz | turuncu "GÜVENLİK KATMANI" |
| Duvar yönleri | Modele hiç sunulmaz. |

Kapalı yol, başladığı hücreye dönen yoldur (kuzey sayısı güneye, doğu sayısı batıya eşit). Aynı diziyi tekrarlasa da kapalı olmayan yol (D, K, D, K merdiveni) yeni hücrelere gittiği için döngü sayılmaz.

Aynı dosyadaki `yon_bilgisi`, istemdeki etiketleri bulur: bir yönden, bulunulan hücreye geri dönmeden, keşfedilmemiş bir yere ve bilinen bir çıkışa en az kaç hamle olduğu. Bu bilgi yalnız isteme yazılır, seçenek elemez.

### LLM'e giden istem

İstem amacı, drone'un bildiklerini ve etiketlerin anlamını anlatır. Hiçbir yönü elemez, kararı modele bırakır. Bir ipucu cümlesi var: "Çıkış yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir." Bu bir algoritma kuralı değil ama modele hangi etiketin kötü olduğunu söylüyor.

- **Sistem mesajı** (5×5 labirent için, `karar.py` içindeki metnin aynısı):

```text
Sen bir keşif drone'unun karar birimisin. 5x5 hücrelik bir labirentin içindesin ve dış duvardaki tek ÇIKIŞI arıyorsun. İç duvarların yerini bilmiyorsun; gezdiğin hücrelerden bir harita çıkarıyorsun. Her hücrede gidebileceğin yönler etiketli verilir (duvarlar listede yoktur); hangisine gideceğine sen karar verirsin. Amacın çıkışa olabildiğince az hamleyle ulaşmak.
Etiketler: ÇIKIŞ = o taraf labirentin dışı. YENİ = hiç gidilmemiş hücre. GEZİLDİ = daha önce gidildi ama o yolun ötesinde keşfedilmemiş yer ya da bilinen çıkış var. GEREKSİZ = o taraf tamamen gezildi, orada keşfedilecek yer kalmadı.
Çıkış yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir.
Cevabını yalnız JSON olarak ver: {"hedef": "...", "yon": "..."}. Önce "hedef"e gitmek istediğin yerin etiketini (ÇIKIŞ, YENİ, GEZİLDİ ya da GEREKSİZ), sonra "yon"a o etiketli seçeneğin yönünü yaz.
```

- **Kullanıcı mesajı:** 2B değerlendirmeden gerçek bir örnek: demo labirenti, üçüncü karar. İstemde sensör ölçümü yok, yalnız haritadan çıkan bilgi var. Bu yüzden Webots'ta aynı durumda istem harfi harfine aynıdır.

```text
Konum: hücre (2,4), labirent 5x5. Ziyaret edilen hücre: 3/25.
Seçenekler:
- GUNEY: GEZİLDİ (geldiğin yön): 1 kez gidildi, o yoldan 2 hamlede keşfedilmemiş bir yere varılır
- BATI: YENİ: hiç gidilmemiş hücre
Hangi yönü seçiyorsun?
```

Modelin cevabı `{"hedef": "YENİ", "yon": "BATI"}` oldu (2,5 sn). Eski istemle aynı hücrede cevap `{"yon": "GUNEY"}` olmuştu: batı hiç gidilmemişken geldiği yöne dönmüştü. Eski istemin tam metni git geçmişinde (`controllers/labirent_drone/karar.py`, commit `71720ba`).

Bulunulan hücrede dışarı açılan bir taraf varsa o seçenek "ÇIKIŞ: bu taraf labirentin dışına açılıyor" diye yazar.

- **Cevap:** `{"hedef": "...", "yon": "..."}`. Ollama'nın `format` alanı bir JSON şeması alır [2]. `hedef` dört etiketten biri, `yon` yalnız sorulan yönlerden biri olabilir; cevap ayrıca denetlenir. Drone'un gideceği yönü `yon` belirler. `hedef`, modele önce ne aradığını yazdırmak için var.
- **Gerekçe:** `-Gerekce` (ya da `LABIRENT_GEREKCE=1`) ile şema `{"hedef": "...", "yon": "...", "gerekce": "..."}` olur. Gerekçe 100 karakterle sınırlıdır, böylece JSON yarıda kesilmez. Varsayılanda gerekçe istenmez; nedeni [Gözlemler](#gözlemler) bölümünde.
- **Tekrar üretilebilirlik:** `temperature` 0,2 ve `seed` 0. Aynı istemde aynı cevap beklenir. Etiketli istemde ölçüm olmadığı için Webots'ta da aynı durumda aynı istem gider; demo ve yedek dünyada Webots'taki hamle dizisi 2B ile aynı çıktı. Eski istemde koridor uzunluğu sensörden geldiği için yollar ayrılabiliyordu ([Gözlemler](#gözlemler)).
- **Arka planda istek:** İstek ayrı bir thread'de gider. Canlı demoda drone düşünürken havada bekler, simülasyon akar. Toplu koşuda (`LABIRENT_DURAKLAT=1`) simülasyon cevabı bekler.
- **Bırakılan istek:** HTTP sınırı, karar sınırından 1 sn uzun. Süre aşılıp yedeğe geçilince istek kısa sürede kapanır ve Ollama onu bırakır. İlk sürümde bu sınır 60 sn'ydi. Bırakılan istekler Ollama'yı meşgul ediyor, sonraki kararlar kuyrukta bekleyip zincirleme geç kalıyordu.
- **Isınma:** `demo.ps1` modeli boş mesajlı bir istekle belleğe yükler. Ollama belgesine göre `messages` boşsa model belleğe yüklenir [2]. `keep_alive` 30 dk'ya ayarlanır (varsayılanı 5 dk [2]). Controller da kalkışta modeli 1 token'lık bir istekle ısıtır.

### Trémaux ve "izinli yön"

`klasik` ve `llm-kisitli` modlarında yönü Trémaux belirler (`tremaux.py`). `llm` modunda Trémaux karar vermez, yalnız hafıza tutar: istemdeki ziyaret ve geçiş sayıları buradan gelir.

**İşaretler.** Bir hücre kenarındaki geçidin iki ucu vardır ve her uca "giriş" denir. Drone bir geçitten her geçişinde, çıktığı hücredeki girişi ve vardığı hücredeki girişi birer kez işaretler.

**İzinli yönler.** Drone bir hücreye varınca açık taraflar girişlerdir. Wikipedia'daki kurallardan [1] ilk uyan, hangi girişlerin izinli olduğunu belirler:

1. Yalnız az önce geçilen giriş işaretliyse (ya da hiçbiri işaretli değilse), işaretsiz girişlerin hepsi izinlidir. Ekranda "Kavşak: keşfedilmemiş yollar" yazar.
2. Başka girişler de işaretliyse ve az önce geçilen giriş iki kez işaretlenmemişse, yalnız geri dönüş izinlidir. Ekranda "Döngü kapandı: geldiği yoldan geri dön" yazar.
3. Yoksa en az işaretli girişler izinlidir: işaretsiz varsa onlar, yoksa bir kez işaretliler. İki kez işaretli bir giriş hiç izinli olmaz. Ekranda "En az geçilen yol" ya da "Çıkmaz: geri dön" yazar.

Bizim eklediğimiz kural: bulunulan hücrede dış duvara açılan bir taraf varsa yalnız o izinlidir ve drone doğrudan çıkar.

İzinli tek yön varsa karar otomatiktir. Birden fazlaysa `klasik` mod ilkini alır. `llm-kisitli` mod ise bunları modele sorar. Bu yüzden eski sürümde LLM'in seçimi çıkışı hiç tehlikeye atmıyordu: hangi izinli yön seçilirse seçilsin Trémaux çıkışı garanti eder. Algoritma, geçitleri iyi tanımlı her labirentte çalışır ama en kısa yolu garanti etmez [1].

### Algı

Crazyflie modelinde dört yöne bakan mesafe sensörü var [4]. Drone hücre merkezine varınca bu dört sensörü dört adım boyunca okur ve ortalar. Ölçülen uzaklık, o tarafın hücre kenarına olan uzaklığından yarım hücreden fazla büyükse o taraf açık sayılır. Bu eşik, drone'un o anki konumuna göre hesaplanır.

Webots'ta "generic" tipindeki mesafe sensörünün ışını, Solid düğümlerin bounding object'ine çarpar [6]. Bu yüzden her duvarın bir bounding object'i var.

### Uçuş

- Bitcraze'in hız ve irtifa PID kontrolcüsü değiştirilmeden kullanılır (MIT lisanslı) [3].
- Üstünde, hücre merkezine doğru hız komutu veren bir P-denetleyici var: kazanç 2,0, hız en çok 0,5 m/s.
- Drone hep doğuya bakar. Böylece sensörler doğrudan pusula yönlerine karşılık gelir.
- Kalkışta drone yerden kesilene kadar irtifa hedefi 0,3 m fazla tutulur. Bu olmadan PID'in integral terimi yavaş birikiyor ve drone 3,4 sn yerde bekliyordu.

### Ekran

Yazılar Webots Supervisor etiketleriyle (`setLabel`) çizilir. Zemindeki şeritler simülasyon sırasında dünyaya eklenen düğümlerdir.

Belge, etiket metninde yalnız 32–127 arası karakterleri öngörüyor [5]. R2023b'de Arial yazı tipiyle Türkçe harflerin düzgün çizildiğini ekran görüntüleriyle denedik.

### CPU paylaşımı: Webots ve Ollama

GPU'suz bir makinede model ve Webots aynı CPU çekirdeklerini paylaşır. Geliştirme ortamında (4 çekirdek, GPU yok) Webots toplu koşusu, model düşünürken bir çekirdeği %100 kullandı. Ollama ise varsayılan olarak 4 iş parçacığı açtı (kayıtta `n_threads = 4`). Bu durumda üretim hızı token başına 2,7 sn'ye düştü ve bütün kararlar süre sınırına takıldı. Webots kapalıyken aynı modelle karar medyanı 3,0 sn idi (2B değerlendirme).

`LABIRENT_CEKIRDEK=3` ile (Ollama'nın `num_thread` seçeneği [2]) Webots koşularında karar medyanı 3,6–3,9 sn'ye indi, en kötü karar 7,0 sn oldu. 82 kararın hepsi sınırın içinde kaldı. `demo.ps1` bu değeri varsayılan olarak fiziksel çekirdek sayısının bir eksiğine ayarlar. Model çoğunlukla GPU'da çalışıyorsa bu ayarın etkisi azdır; bunu laptopta ölçmedik.

## Sonuçlar (gerçek model)

**Ölçüm ortamı:** geliştirme ortamı (Linux, 4 CPU çekirdeği, GPU yok), Ollama 0.40.24, `qwen2.5:3b` (3,1 milyar parametre, Q4_K_M nicemleme; `ollama show` çıktısı). Ayarlar: `temperature` 0,2, `seed` 0, süre sınırı 10 sn. Eski istemde cevap yalnız yöndü; etiketli istemde önce hedef etiketi, sonra yön.

**Laptopta hız testi** (Windows, RTX 4060, `tools/llm_hiz_testi.py`, 5 karar): modelin ilk yüklenmesi 9,7 sn, karar medyanı 0,20 sn, en kötü 0,50 sn; 5 cevabın 5'i geçerli. Bu, yukarıdaki CPU ölçümünden (medyan 3,0 sn) yaklaşık 15 kat hızlı; model büyük olasılıkla GPU'da çalıştı. Laptopta Webots'ta demo dünyasında eski istemle bir `llm` koşusu yapıldı: 23 hamlede çıktı (59,5 sn), 18 kararı model, 4 hamleyi güvenlik katmanı verdi, 1 hamle otomatikti; kararlar ekranda 0,2 sn görünüyordu. Aynı dünyada buradaki CPU koşusu 55 hamle sürmüştü; model aynı ama cevaplar farklı. Etiketli istem laptopta henüz denenmedi. Aşağıdaki 2B değerlendirme laptopta tekrarlanmadı.

### Etiketli istem: 2B, 10 labirent

Aynı 10 labirent ve aynı ayarlar; yalnız istem değişti. `klasik`, `sahte` ve eski istemli `llm` sütunları aşağıdaki [eski ölçümden](#2b-değerlendirme-10-labirent-dört-mod-eski-istem).

| Seed | En kısa yol | `klasik` | `sahte` | `llm`, eski istem | `llm`, ÇIKMAZ etiketi | `llm`, etiketli (GEREKSİZ) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 19 | 19 | 41 | 55 | 25 | 27 |
| 2 | 8 | 16 | 30 | 56 | 18 | 16 |
| 3 | 10 | 34 | 38 | 84 | 70 | 60 |
| 4 | 11 | 23 | 29 | 61 | 21 | 21 |
| 5 | 17 | 37 | 17 | 69 | 45 | 45 |
| 6 | 19 | 33 | 23 | 71 | 37 | 39 |
| 7 | 13 | 17 | 13 | 69 | 15 | 15 |
| 8 | 10 | 10 | 24 | 64 | 10 | 10 |
| 9 | 18 | 18 | 18 | 54 | 36 | 36 |
| 10 | 17 | 23 | 25 | 63 | 35 | 23 |
| **Ortalama** | 14,2 | 23,0 | 25,8 | 64,6 | 31,2 | **29,2** |

50'yi aşan sayılarda bütçe doldu ve çıkışa güvenlik katmanı götürdü. Eski istemde bu 10 labirentin hepsinde oldu, etiketli istemde yalnız seed 3'te.

| `llm` kararları | Eski istem | Etiketli istem |
| --- | --- | --- |
| LLM kararı | 382 | 246 |
| Geldiği yön seçenekteyken geri döndü | 225/379 (%59) | 23/243 (%9) |
| Listedeki ilk yönü seçti (rastgele seçimde beklenen) | %63 (%45) | %46 (%44) |
| Başka seçenek varken GEREKSİZ yönü seçti | – | 12/246 |
| Güvenlik katmanı: döngü + bütçe (hamle) | 80 + 146 | 10 + 10 |
| Karar süresi, medyan (en kötü) | 3,00 sn (9,03) | 2,39 sn (5,46) |
| İstem / cevap, medyan token | 413 / 9 | 459 / 18 |

- Döngü koruması 10 kez devreye girdi: 8 kez iki hücre arası gidip gelme, 1 kez 4 hamlelik, 1 kez 6 hamlelik döngü.
- Model 246 kararın 59'unda (%24) `hedef`e o hücrede olmayan bir etiket yazdı, ör. bütün seçenekler GEZİLDİ iken "YENİ". Hedef listede olan bir etiket olduğunda yönü hep o etiketli seçeneklerden seçti.
- Seed 3'te model 20 ile 40. hamleler arasında, iki ya da üç GEZİLDİ yön arasında seçim yaparken (3,1), (3,2), (3,3) hücrelerinde dolaştı. İstemde her GEZİLDİ yönün keşfedilmemiş yere kaç hamle uzak olduğu yazıyordu, model bunu kullanmadı.

**İstem nasıl geliştirildi.** Ara denemeler, kayıtlı koşulardaki labirent durumları tekrar oynatılarak yapıldı (`tools/istem_deneyi.py`). Seçenekleri farklı etiketli durumlarda modelin "doğru tür" yönü seçip seçmediği sayıldı: ÇIKIŞ varsa ÇIKIŞ, yoksa YENİ, o da yoksa en yakın GEZİLDİ.

1. Önce istemdeki sayılar haritadan gelen sayılarla değiştirildi ("bu yoldan keşfedilmemiş bir yere en az 3 hamle"). İlk iki labirentte 67 ve 54 hamle sürdü, eski istemden iyi değildi. Model yine çoğunlukla ilk yönü aldı. Koşu durduruldu (`sonuclar/istem_gelistirme/2b_sayili_kismi_kararlar.jsonl`).
2. Sayılar yerine etiketler ve "önce hedef, sonra yön" biçimi denendi. Kötü yönün etiketi önce "BOŞ", sonra "ÇIKMAZ" oldu. ÇIKMAZ ile 10 labirentte ortalama 31,2 hamle (`sonuclar/istem_gelistirme/2b_cikmaz.csv`). Seed 3'te model hedefe "ÇIKIŞ" yazıp ÇIKMAZ yönüne gitti ve bütçe doldu (70 hamle). Küçük model "ÇIKMAZ"ı "ÇIKIŞ"la karıştırıyor gibi.
3. Etiket "GEREKSİZ" oldu: 29,2 hamle. Son sürüm bu.

Kayıtlı durumlarda, aynı araçla (`temperature` 0, `seed` 0):

| Biçim ve kötü yönün etiketi | Eski istemin kayıtları, seed 1–2 (30 durum) | ÇIKMAZ koşusunun kayıtları, seed 3, 5, 6, 9 (40 durum) |
| --- | --- | --- |
| Yalnız yön, GEREKSİZ | 26 doğru, 4 kez GEREKSİZ | 27 doğru, 10 kez GEREKSİZ |
| Önce hedef, BOŞ | 24 doğru, 5 kez BOŞ | 29 doğru, 10 kez BOŞ |
| Önce hedef, ÇIKMAZ | 28 doğru, 2 kez ÇIKMAZ | 27 doğru, 11 kez ÇIKMAZ |
| Önce hedef, GEREKSİZ (son sürüm) | 23 doğru, 7 kez GEREKSİZ | 32 doğru, 6 kez GEREKSİZ |

Bu deneyler küçük ve sonuçları karışık. Etiketler belirgin fark yarattı. "Önce hedef" biçiminin katkısı belirsiz: ilk 30 durumda yalnız yön daha iyi, zor 40 durumda önce hedef daha iyi. Tam 10 labirentlik koşu yalnız "önce hedef" biçimiyle yapıldı. Araç çıktısı: `sonuclar/istem_gelistirme/istem_deneyi.txt`.

Dosyalar: `sonuclar/2b_qwen2.5-3b_etiketli.csv` ve `sonuclar/2b_qwen2.5-3b_etiketli_kararlar.jsonl`.

### 2B değerlendirme: 10 labirent, dört mod (eski istem)

`tools/degerlendir_2b.py`, controller'ın karar kodunu (`pilot.py`, `karar.py`) Webots olmadan bir ızgara üzerinde koşar. Açık taraflar sensörden değil doğrudan labirentten okunur ve uçuş yoktur. LLM'e giden istem controller'ınkiyle aynıdır. Labirentler seed 1–10, 5×5. Ölçüm seed 1–20 için başlatıldı ama süre yüzünden 10. labirentten sonra durduruldu. Dosyalarda yalnız tamamlanan 1–10 var.

| Mod | Çıkış | Ort. hamle | En kısa yolun katı | Hamlelerin modelin seçtiği kısmı | Güvenlik katmanı hamlesi (ort.) | Yedek | Karar süresi (medyan / en kötü) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 10/10 | 23,0 | 1,71 | %0 | 0 | 0 | – |
| `llm-kisitli` (eski sürüm) | 10/10 | 24,8 | 2,03 | %21 | 0 | 0 | 2,76 / 6,16 sn |
| `llm` (tam yetki) | 10/10, **hepsinde çıkışa güvenlik katmanı götürdü** | 64,6 | 5,00 | %59 | 22,6 | 0 | 3,00 / 9,03 sn |
| `sahte` (elle yazılmış kural, LLM değil) | 10/10 | 25,8 | 2,04 | %91 (kural) | 0,2 | 0 | – |

- En kısa yolun ortalaması 14,2 hamle. "En kısa yolun katı" sütunu, her labirentte hamle sayısının en kısa yola oranının ortalamasıdır.
- **`llm` modunda model 10 labirentin hiçbirinde 50 hamlelik bütçe içinde çıkışa varamadı.** Bütçe dolana kadar ortalama 12,5 hücre gezdi. Trémaux aynı labirentlerden ortalama 23 hamlede çıktı. Güvenlik katmanının ortalama 22,6 hamlesinin 8'i gidip gelme korumasından, 14,6'sı bütçe dolduktan sonra çıkışa giden yoldan geliyor.
- Yedek sütunu, süre sınırını aşan ya da geçersiz cevap sayısıdır. 433 LLM cevabının hepsi geçerli bir yöndü ve sınırın içinde geldi.

Dosyalar: `sonuclar/2b_qwen2.5-3b.csv` (labirent başına bir satır) ve `sonuclar/2b_qwen2.5-3b_kararlar.jsonl`. JSONL dosyasında her karar için hücre, seçenekler, istem, modelin ham cevabı, süre ve Ollama'nın token sayaçları kayıtlı.

### Webots: demo dünyaları, gerçek model

Koşular `tools/toplu_kosu.py` ile görüntüsüz Webots'ta yapıldı, `LABIRENT_CEKIRDEK=3` ayarıyla. `klasik` satırları Ollama'sız [kabul koşusundan](#webots-kabul-koşusu). Model düşünürken simülasyon bekler (`LABIRENT_DURAKLAT=1`), bu yüzden uçuş süresine düşünme dahil değil.

| Dünya | Mod | Sonuç | Hamle (en kısa yol) | LLM | Güvenlik: gidip gelme + bütçe | Otomatik | Uçuş | LLM karar süresi: medyan (en az–en çok) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| demo (seed 121) | `llm`, etiketli istem | çıktı | 17 (11) | 13 | 1 + 0 | 3 | 46,9 sn | 3,22 sn (2,92–6,13) |
| demo (seed 121) | `llm`, eski istem | çıktı | 55 (11) | 45 | 3 + 5 | 2 | 125,9 sn | 3,86 sn (3,10–6,95) |
| demo (seed 121) | `llm-kisitli` | çıktı | 11 (11) | 3 | 0 | 8 | 28,8 sn | 3,40 sn (3,27–3,46) |
| demo (seed 121) | `klasik` | çıktı | 15 (11) | – (Trémaux 3) | – | 12 | 37,6 sn | – |
| yedek (seed 123) | `llm`, etiketli istem | çıktı | 22 (12) | 18 | 2 + 0 | 2 | 53,1 sn | 3,41 sn (2,63–3,87) |
| yedek (seed 123) | `llm`, eski istem | çıktı | 44 (12) | 31 | 7 + 0 | 6 | 101,6 sn | 3,56 sn (2,59–4,67) |
| yedek (seed 123) | `llm-kisitli` | çıktı | 12 (12) | 3 | 0 | 9 | 31,0 sn | 2,99 sn (2,65–3,18) |
| yedek (seed 123) | `klasik` | çıktı | 18 (12) | – (Trémaux 4) | – | 14 | 44,2 sn | – |

- **Etiketli istemle iki dünyada da model bütçe dolmadan çıktı.** Hamle dizileri 2B değerlendirmedekiyle harfi harfine aynı (demo: `KKBGGBKKGKGGGDGDG`). Güvenlik katmanının hamleleri iki hücre arası gidip gelmeden geldi.
- Yedek hiç olmadı: eski istemle 82, etiketli istemle 31 LLM kararının hepsi 10 sn içinde geçerli geldi.
- **Eski istemle demo dünyasında model 50 hamlede çıkışa varamadı.** Bütçenin son 25 hamlesinde üç hücrelik bir koridorda gidip geldi (G, G, K, K tekrarı). O zamanki gidip gelme koruması yalnız iki hücre arasındaki gidip gelmeyi (K, G, K, G) yakalıyordu, bu dört hamlelik tekrarı yakalamadı (koruma sonra genişletildi). Bütçe dolunca çıkışa güvenlik katmanı götürdü.
- Eski istemle yedek dünyada model 44 hamlede çıktı. 7 hamleyi gidip gelme koruması verdi. Son hamlede çıkış seçenekler arasındaydı ve model onu seçti.
- `llm-kisitli` iki dünyada da en kısa yoldan çıktı. Modelin üç kararı da Trémaux'nun eşit bıraktığı yönler arasındaydı.
- Canlı demoda drone düşünürken havada bekler, yani izleyicinin gördüğü süre uçuş ile düşünmenin toplamıdır. Bu makinedeki karar süreleriyle demo dünyasındaki `llm` koşusu etiketli istemle yaklaşık 1,5 dakika sürer: 46,9 sn uçuş ve 44,7 sn düşünme (eski istemle 125,9 sn uçuş ve 178,2 sn düşünme). Laptoptaki hız testinde karar medyanı 0,20 sn çıktı; bu hızla düşünme birkaç saniyede kalmalı. Etiketli istemde cevap iki kat uzun (medyan 18 token, eskiden 9), yani laptopta karar biraz uzayabilir. Bu bir tahmin.

Dosyalar: `sonuclar/webots_qwen2.5-3b_etiketli/` (etiketli istem) ve `sonuclar/webots_qwen2.5-3b/` (eski istem); özet CSV ve her koşunun bütün kararlarını içeren JSON.

### Webots kabul koşusu

Ollama gerektirmeyen iki mod 12 labirentte (seed 1–10, demo ve yedek dünya) görüntüsüz Webots'ta koşuldu: 24 koşu, aynı anda ikişer. Amaç her koşunun çıkışa vardığını ve sensörle uçuşun 2B değerlendirmeyle aynı kararları ürettiğini görmek.

| Mod | Çıkış | Ort. hamle | En kısa yolun katı | Uçuş: ortalama (en az–en çok) | Hamle dizisi 2B ile aynı |
| --- | --- | --- | --- | --- | --- |
| `klasik` | 12/12 | 21,9 | 1,66 | 52,9 sn (26,6–86,2) | 12/12 |
| `sahte` (elle yazılmış kural, LLM değil) | 12/12 | 22,8 | 1,80 | 54,7 sn (33,2–95,0) | 4/12 |

- `klasik` modda 12 labirentin hepsinde Webots'taki hamle dizisi 2B değerlendirmedekiyle harfi harfine aynı. Sensörden okunan açık yönler her hücrede labirentin gerçek duvarlarıyla uyuştu. Bir hamle 2,3–2,7 sn uçuş sürdü.
- `sahte` modda 8 labirentte yol ayrıldı ve iki neden bulundu. Birincisi, 2B aracı kuralın rastgele sayı üretecini labirentin seed'iyle başlatıyor, controller ise hep 0 ile. 2B aracını controller gibi 0 ile koşunca Webots'la aynı yol 12 labirentin 6'sında çıktı. Kalan 6 labirentte yol, iki seçenek kuralın koridora kadarki bütün ölçütlerinde eşitken ayrıldı: ikisine de hiç gidilmemişti ve 2B'de ikisinin koridoru da tam 0,88 m'ydi. 2B'de seçimi sonraki ölçüt belirledi (beş labirentte dış duvara yakınlık, birinde rastgele sayı). Webots'ta sensör iki koridoru santimetre düzeyinde farklı ölçtü ve seçimi koridor belirledi. İstemde ikisi de "0.9 m" görünüyordu.
- 251 sahte kararın yanında güvenlik katmanı bir kez devreye girdi (seed 1, gidip gelme koruması). Yedek hiç olmadı.

Dosya: `sonuclar/webots_kabul.csv` (koşu başına bir satır, hamle dizisiyle).

### Daha büyük model: `qwen2.5:7b` (2B, kısa deneme)

Sorun model boyutundan mı diye aynı istemle `qwen2.5:7b`'yi de denedik (7,6 milyar parametre, Q4_K_M, dosyası 4,7 GB). Ayarlar 3B ile aynı, yalnız süre sınırı 30 sn. Bu makinede GPU olmadığı için 7B'nin kararı medyan 6,5 sn sürdü; hiçbir karar sınıra takılmadı. Ölçüm 7 labirent için başlatıldı, süre yüzünden 3 labirentten sonra durduruldu.

| Labirent | En kısa yol | `klasik` | 3B `llm` | 7B `llm` |
| --- | --- | --- | --- | --- |
| demo (seed 121) | 11 | 15 | 39 | 55, bütçe doldu |
| yedek (seed 123) | 12 | 18 | 56, bütçe doldu | 60, bütçe doldu |
| seed 1 | 19 | 19 | 55, bütçe doldu | 65, bütçe doldu |

| Aynı üç labirentte LLM kararları | 3B | 7B |
| --- | --- | --- |
| Karar sayısı | 111 | 131 |
| Geldiği yöne döndü | %48 | %40 |
| Hiç gidilmemiş komşu varken gidilmiş birini seçti | 30/60 (%50) | 32/49 (%65) |
| Listedeki ilk seçeneği seçti (rastgele seçimde beklenen %44) | %67 | %69 |
| İlk 50 hamlede gezilen hücre (labirent başına) | 14, 13, 15 | 8, 10, 7 |
| Karar süresi, medyan (en kötü) | 2,63 sn (5,28) | 6,47 sn (9,13) |

7B geldiği yöne daha az döndü ama daha az hücre gezdi. Üç labirentte de altı hamlelik bir döngüye takıldı: demo ve yedek dünyada bir koridorda inip çıktı (G, G, G, K, K, K tekrarı), seed 1'de B, D, K, G, K, G tekrarı. Bu üç labirentte modeli büyütmek sonucu düzeltmedi. Bu yüzden varsayılan model 3B kaldı.

Dosyalar: `sonuclar/model_kiyas/`. Tablodaki `klasik` ve 3B'nin seed 1 değerleri 10 labirentlik ölçümden.

### Gözlemler

- **Eski istemle model çoğu zaman geldiği yere dönüyordu.** `llm` modunda geldiği yön seçenekler arasındayken model 379 kararın 225'inde (%59) geri döndü. Hiç gidilmemiş bir komşu varken 190 kararın 109'unda daha önce gidilmiş bir komşuyu seçti. İki bilgi de istemde yazıyordu ("geldiğin yön", "hiç gidilmedi"). Gidip gelme koruması bu yüzden eklendi. Etiketli istemle geri dönme oranı %9.
- **Listedeki ilk seçeneğe eğilim.** Model 382 kararın 239'unda (%63) listedeki ilk seçeneği seçti. Seçim rastgele olsaydı beklenen oran %45'ti (her kararda 1/seçenek sayısı, kararlar üzerinden ortalama). Seçenekler hep kuzey, doğu, güney, batı sırasıyla yazılıyor. Etiketli istemle oran %46, rastgele seçimde beklenen %44: eğilim görünmüyor. Sırayı karıştırmayı denemedik.
- **`llm-kisitli` neredeyse `klasik` kadar iyi, çünkü işi Trémaux yapıyor.** Trémaux yönleri elediği için modelin seçimi sonucu az etkiliyor: 24,8 hamle, Trémaux'da 23,0. Model 10 labirentte yalnız 51 kez soruldu. Geri bildirimdeki tespit ("çıkış LLM'siz de garanti") ölçümde de görülüyor.
- **Cevaplar hep geçerli.** Ollama'nın JSON şeması desteği [2] sayesinde eski istemle 433, etiketli istemle 2B'de 246 cevabın hepsi sorulan yönlerden biriydi.
- **Gerekçe istemek kararı yavaşlatıyor, gerekçeler de işe yaramıyordu.** İlk sürümde model yönün yanında 12 kelimelik bir gerekçe de yazıyordu. Aynı 10 durumda gerekçelerin 2'si talimatı aynen kopyaladı ("en fazla 12 kelimelik Türkçe tek cümle"), 2'si seçilen yönle çelişti. Yalnız yön istemek medyan karar süresini 4,75 sn'den 2,5 sn'ye indirdi. Bütün cevaplar `sonuclar/gerekce_denemesi.md` dosyasında.
- **Webots ile aynı CPU.** GPU'suz makinede Webots ve Ollama aynı çekirdekleri paylaşınca kararlar süre sınırına takıldı. Ayrıntı: [CPU paylaşımı](#cpu-paylaşımı-webots-ve-ollama).
- **Döngü koruması 4 ve 6 hamlelik tekrarlara genişletildi.** Eski istemle 2B koşularda 10 labirentin 8'inde, ilk 50 hamle içinde aynı dört ya da altı hamlelik kapalı dizinin üst üste tekrar edildiği görülmüştü (ör. G, G, K, K, G, G, K, K). Koruma artık 2, 4 ve 6 hamlelik kapalı tekrarları yakalıyor. Etiketli istemle 10 labirentte 10 kez devreye girdi. Yakalamadığı dolaşmalar var: seed 3'te üç hücre arasında, her seferinde biraz farklı gidip geldi.
- **Eski istemle aynı labirentte 2B ve Webots farklı yollar.** 3B model demo dünyasından 2B değerlendirmede 39, Webots'ta 55 hamlede çıktı; yedek dünyada bu sayılar 56 ve 44. Model iki ortamda ilk kez farklı cevap verdiğinde (demo dünyasında 3., yedek dünyada 23. soruda) iki istem arasındaki tek fark geldiği yönün koridoruydu: 2B'de "0.9 m", Webots'ta "0.8 m". Webots koşularının istemlerinde geldiği yönün koridoru 324 satırın 187'sinde 2B'dekinden kısa yazıldı, hiç uzun yazılmadı; öteki yönlerin 444 satırının hepsi 2B ile aynıydı. Muhtemel neden, drone'un hücre merkezinde değil 5 cm'lik varış toleransı içinde, geldiği tarafta durması. Yani istemdeki tek bir rakam modelin cevabını değiştirebiliyor. Ollama'nın iki ortamda farklı iş parçacığı sayısıyla (3 ve 4) çalışmasının da payı olabilir; bunu ayrıca ölçmedik. `klasik` modda kararlar koridor uzunluğuna bağlı olmadığı için iki ortamın yolları aynı ([Webots kabul koşusu](#webots-kabul-koşusu)). Etiketli istemde koridor uzunluğu yok; demo ve yedek dünyada 2B ile Webots'un yolu aynı çıktı.

## Varsayımlar ve dürüstlük notları

- **Drone neyi biliyor?** Labirentin dış boyutunu (5×5), hücre boyunu (0,6 m), GPS konumunu ve kendi yönünü. İç duvarları bilmez, sensörleriyle bulur. Gezdiği hücrelerin açık taraflarını hafızada tutar; istemdeki etiketler bu basit ızgara haritasından çıkar. SLAM ya da kamerayla görme yok.
- **LLM ne iddia ediyor?** Drone'u Trémaux'dan hızlı yapmak iddiasında değil. Kararları model veriyor ve sonucu ölçülüyor. Eski istemle 3B model Trémaux'dan belirgin biçimde kötüydü. Etiketli istemle 10 labirentin 9'unda bütçe dolmadan çıktı ama ortalamada hâlâ Trémaux'dan kötü: 29,2'ye 23,0 hamle ([Sonuçlar](#sonuçlar-gerçek-model)).
- **Zekânın bir kısmı etiketlerde.** Etiketleri kod hesaplıyor: bilinen harita üzerinde genişlik öncelikli arama. "Önce ÇIKIŞ, sonra YENİ, sonra en yakın GEZİLDİ" diye basit bir kural bu etiketlerle aynı işi yapar. Güvenlik katmanı da buna benzer çalışır: en yakın keşfedilmemiş yere gider. Model bu sıralamayı istemdeki tanımlardan ve ipucu cümlesinden çıkarıp çoğu zaman uyguluyor. Seçenek elenmiyor ve model kuralın dışına çıkabiliyor: 246 kararın 12'sinde başka seçenek varken GEREKSİZ yönü seçti. Bu labirentlerde, etiketler verildikten sonra model bu basit kuraldan daha iyi bir şey yapmıyor. Katkısı, kararı doğal dilde verilen bilgiden kendisinin çıkarması; kural koda yazılmadı.
- **Ölçüm ortamı laptop değil.** Gerçek model ölçümleri geliştirme ortamında yapıldı: Linux, 4 CPU çekirdeği, GPU yok. Laptopta (RTX 4060) yalnız hız testi koşuldu: karar medyanı 0,20 sn ([Sonuçlar](#sonuçlar-gerçek-model)). 2B değerlendirme ve Webots koşuları laptopta tekrarlanmadı. Aynı `seed` ile bile GPU'daki sayısal farklar bazı cevapları değiştirebilir.
- **`demo.ps1` laptopta bir kez sonuna kadar gitti.** Geliştirme ortamında PowerShell yok, betik orada yalnız statik olarak denetlendi. Laptoptaki ilk çalıştırmada Webots'u bulamadı, çünkü Webots `C:\Webots` klasörüne kurulmuştu; kayıt defterinden arama bu yüzden eklendi. İkinci çalıştırmada Webots açılırken MySQL Shell'in OpenSSL DLL'i bir hata penceresi çıkardı, sonra demo eski istemle sonuna kadar gitti (23 hamle). Bu iki düzeltme (kayıt defteri, PATH temizliği) laptopta henüz denenmedi.
- **Kamera açısı:** Kamera, zemin görüntünün tamamını kaplayacak şekilde ayarlı. Görüntüyü fareyle döndürürsen arka plan görünür ve yazılar okunması zor bir zemine düşebilir. Reload World kamerayı da geri getirir.

## Testler

`labirent_drone/` klasöründen:

```bash
python -m unittest discover -s tests
```

177 birim testi var. Webots ve Ollama gerekmez; Ollama istemcisi, testin açtığı küçük bir HTTP sunucusuyla denenir.

| Dosya | Ne denetleniyor |
| --- | --- |
| `test_pilot.py` | Her modda kimin karar verdiği; `llm` modunda bütün açık yönlerin sorulması; 2, 4 ve 6 hamlelik döngü koruması (kapalı olmayan tekrar döngü sayılmaz); bütçe dolunca güvenlik katmanı; her labirentten çıkış |
| `test_guvenlik.py` | Güvenlik katmanının bilinen çıkışa ya da en yakın keşfedilmemiş kapıya yönelmesi; istemdeki etiketlerin kaynağı (`yon_bilgisi`) |
| `test_tremaux.py` | İşaretler, üç Trémaux kuralı, dış duvardaki açıklıktan çıkış, serbest harekette duvar denetimi |
| `test_karar.py` | İstem ve etiketler, JSON şeması (önce hedef, sonra yön), cevap denetimi, süre sınırı, HTTP sınırı, `num_thread`, gerekçeli ve gerekçesiz biçim |
| `test_algi.py`, `test_ucus.py`, `test_ekran.py` | Sensörden açık yön, hız komutları, ekran metni ve zemin şeritleri (saf fonksiyonlar) |
| `test_labirent.py`, `test_dunya.py` | Seed'den labirent üretimi, en kısa yol, `.wbt` dünyasının içeriği (ışıklar, taban ve hücre çizgileri, duvar başlıkları, yalnız görsel drone halkası); demo dünyalarının üreticiyle güncel olması |
| `test_ayarlar.py`, `test_llm_hiz.py`, `test_degerlendir_2b.py` | Ortam değişkenleri; hız testi ve 2B değerlendirme araçları |

Controller'ın kendisi (`labirent_drone.py`) birim testinde yok. Webots'ta `tools/toplu_kosu.py` ile koşularak denendi.

## Dosyalar

```text
labirent_drone/
  demo.ps1                     laptopta tek komutla demo
  worlds/demo.wbt, yedek.wbt   demo dünyaları (seed 121 ve 123) ve yanlarındaki .wbproj ayarları
  controllers/labirent_drone/
    labirent_drone.py          Webots controller: durum makinesi, uçuş, ekran
    pilot.py                   karar akışı: dört mod, kim ne zaman karar verir (Webots'tan bağımsız)
    guvenlik.py                güvenlik katmanı (en yakın keşfedilmemiş yön) ve istemdeki etiketler, BFS ile
    karar.py                   LLM istemi, Ollama istemcisi, süre sınırlı karar, sahte LLM
    tremaux.py                 Trémaux: işaretler, izinli yönler, ziyaret ve geçiş sayıları
    labirent.py                seed'den labirent üretimi (DFS ve döngü), en kısa yol
    algi.py                    sensör okumasından açık yönler ve LLM'e giden durum
    ucus.py                    hedefe hız, gövde dönüşümü, varış denetimi
    ekran.py                   etiketler ve zemin şeritleri
    ayarlar.py                 argüman ve ortam değişkeni okuma
    pid_controller.py          Bitcraze PID kontrolcüsü (MIT, değiştirilmedi)
  tools/
    llm_hiz_testi.py           Ollama modellerinin karar hızını ölçer
    degerlendir_2b.py          modları Webots'suz, aynı karar koduyla çok sayıda labirentte karşılaştırır
    toplu_kosu.py              Webots'u görüntüsüz çok sayıda seed'le koşar, CSV yazar (Linux)
    dunya_uret.py              seed'den .wbt dünyası üretir
    istem_deneyi.py            istem biçimlerini kayıtlı labirent durumlarında karşılaştırır (Ollama gerekir)
  tests/                       birim testleri
  sonuclar/                    ölçüm CSV'leri ve karar kayıtları; istem_gelistirme/ ara denemeler
  docs/tasarim.md              tasarım notu
```

## Ayarlar (ortam değişkenleri)

Ortam değişkeni, dünyadaki `controllerArgs` ayarından önce gelir. `demo.ps1` bunları kendisi ayarlar.

| Değişken | Anlamı | Varsayılan |
| --- | --- | --- |
| `LABIRENT_MOD` | `llm`, `llm-kisitli`, `klasik` ya da `sahte` | `llm` |
| `LABIRENT_MODEL` | Ollama model adı | `qwen2.5:3b` |
| `LABIRENT_OLLAMA` | Ollama adresi | `http://127.0.0.1:11434` |
| `LABIRENT_SURE` | LLM cevabı için süre sınırı (sn) | `10` |
| `LABIRENT_CEKIRDEK` | Ollama'nın CPU iş parçacığı sayısı (`num_thread`) | boş: Ollama seçer |
| `LABIRENT_GEREKCE` | `1` ise modelden kısa bir gerekçe de istenir | yok |
| `LABIRENT_DURAKLAT` | `1` ise model düşünürken simülasyon durur (toplu koşu) | yok |
| `LABIRENT_ZAMAN` | Uçuş süresi sınırı (sn, düşünme hariç) | `240` |
| `LABIRENT_SONUC` | Sonucun yazılacağı JSON dosyası (her kararın kaydıyla) | yok |
| `LABIRENT_CIK` | `1` ise bitince Webots'u kapatır | yok |
| `LABIRENT_EKRAN` | Ekran görüntülerinin kaydedileceği klasör | yok |

## Geliştirme ortamında (Linux)

```bash
# seed'den yeni bir dünya üret
python tools/dunya_uret.py --seed 7 --cikti worlds/labirent_s7.wbt

# modları Webots'suz karşılaştır (Ollama açıkken)
python tools/degerlendir_2b.py --seedler 1-10 --modlar klasik,sahte,llm-kisitli,llm \
    --model qwen2.5:3b --cikti sonuclar/2b.csv --ham sonuclar/2b_kararlar.jsonl

# istem biçimlerini kayıtlı labirent durumlarında karşılaştır (Ollama açıkken)
python tools/istem_deneyi.py sonuclar/2b_qwen2.5-3b_kararlar.jsonl --seedler 1,2 --durum 30 \
    --bicimler yon,hedef --etiket GEREKSİZ

# Webots'u görüntüsüz koş (xvfb-run ile); gerçek modelle model düşünürken simülasyon bekler
LABIRENT_CEKIRDEK=3 python tools/toplu_kosu.py --seedler 121 --modlar llm --paralel 1 \
    --cikti sonuc.csv --ham ham/ --goruntu goruntu/
```

## Kaynaklar

1. Wikipedia, "Maze-solving algorithm", Trémaux's algorithm bölümü: <https://en.wikipedia.org/wiki/Maze-solving_algorithm>
2. Ollama API belgesi (`/api/chat`, `format` ile JSON şeması, `options` örneğinde `num_thread`, `keep_alive`, boş mesajla model yükleme): <https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md>
3. Webots R2023b, Bitcraze Crazyflie PID kontrolcüsü (MIT): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects/robots/bitcraze/crazyflie/controllers/crazyflie_py_wallfollowing/pid_controller.py>
4. Webots R2023b, Crazyflie PROTO: <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects/robots/bitcraze/crazyflie/protos/Crazyflie.proto>
5. Webots R2023b, Supervisor belgesi (`wb_supervisor_set_label`): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/supervisor.md>
6. Webots R2023b, DistanceSensor belgesi: <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/distancesensor.md>
7. Webots R2023b, "The User Interface" (Reload World): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/the-user-interface.md>
8. Webots R2023b, "Starting Webots" (`--mode` seçeneği, Windows'ta `msys64\mingw64\bin`): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/starting-webots.md>
9. Ollama model sayfası, `qwen2.5:3b`: <https://ollama.com/library/qwen2.5:3b>
10. Ollama Windows indirme sayfası: <https://ollama.com/download/windows>
