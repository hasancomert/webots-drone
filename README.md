# Webots projeleri: LLM kararlı labirent drone'u ve NAO güreşi

SE-2026 Güz, Yapay Zekâ için Yazılım Mühendisliği dersi, grup 9.

**Ekip:** Hasan Cömert, Hüseyin Baturalp Yiğit

Repoda iki proje var. Ödevin konusu labirent drone'u. Güreş projesi yarım kaldı ve ödevin parçası değil.

| Klasör | Proje | Durum |
| --- | --- | --- |
| [`labirent_drone/`](labirent_drone/README.md) | Drone, bilmediği bir labirentte çıkışı arar. Yol ayrımlarında yönü yerel bir LLM seçer. Tarayıcı sürümünde 6×6 labirent çizilip denenebilir. | Çalışıyor. Gerçek modelle (Ollama, `qwen2.5:3b`) ölçüldü. |
| `controllers/`, `worlds/`, `protos/`, `local_test/` | IROS 2023 insansı robot güreşi (NAO) | Kurulum ve yerel test altyapısı hazır. Robot controller'ı yazılmadı. |

## Labirent drone

Webots R2023b'de bir Crazyflie drone'u, iç duvarlarını bilmediği 5×5'lik bir labirente bırakılır. Her hücrede dört mesafe sensörüyle açık tarafları ölçer. Yol ayrımlarında hangi yöne gideceğine bilgisayarda Ollama ile çalışan dil modeli (LLM) karar verir. Seçeneklere geldiği yön de dahildir.

Tamamen gezilmiş bir kola açılan yön modele sorulmaz: o taraftaki bütün hücreler gezildi ve hiçbirinde çıkış yoktu. Kod dört durumda modele sormadan hareket eder: çıkmaz sokaktan geri döner, öbür yönlerin hepsi tamamen gezilmişse kalan tek yöne gider, çıkış görününce dışarı çıkar, model daha önce gidilmiş bir yolu seçtiyse o yoldan en yakın keşfedilmemiş yere kadar gider. Güvenlik katmanı yalnız şu durumlarda devreye girer:

- Duvarlar ve tamamen gezilmiş kollar modele sunulmaz.
- Cevap geçersizse ya da 10 sn içinde gelmezse o hamleyi güvenlik katmanı seçer.
- Drone aynı kapalı yolu üst üste iki kez gidiyorsa (2, 4 ya da 6 hamlelik döngü) bir sonraki hamleyi güvenlik katmanı seçer.
- 50 hamlelik bütçe dolarsa çıkışa kadar güvenlik katmanı sürer.

Karşılaştırma için iki mod daha var. `llm-kisitli` modunda model yalnız Trémaux algoritmasının izin verdiği yönlerden seçer; geri bildirimden önceki sürüm buydu. `klasik` modunda kararları yalnız Trémaux verir.

**Sonuçların özeti** (ayrıntılar ve ölçüm ortamı [labirent_drone/README.md](labirent_drone/README.md#sonuçlar-gerçek-model) içinde):

- **İlk istemle tam yetkili model Trémaux'dan çok kötüydü.** 2B değerlendirmede (10 labirent) Trémaux ortalama 23 hamlede çıktı. `qwen2.5:3b` her hücrede karar verince hiçbir labirentte 50 hamlelik bütçe içinde çıkışa varamadı (ortalama 64,6 hamle). Model, geldiği yön seçenekteyken kararların %59'unda geri döndü ve çoğunlukla listedeki ilk yönü aldı.
- **Etiketli istemle model 10 labirentin 9'unda kendisi çıktı.** Her yön haritadan çıkan bir etiketle sunuluyor (ÇIKIŞ, YENİ, GEZİLDİ, GEREKSİZ) ve model önce gitmek istediği yerin etiketini, sonra yönü yazıyor. Ortalama 29,2 hamle; Trémaux'dan kötüydü ama 10 labirentin 5'inde Trémaux kadar ya da ondan iyiydi.
- **Yol takibi sürümüyle model 30 labirentin hepsinde bütçe dolmadan çıktı; ortalamada Trémaux'dan biraz iyi, basit bir kuraldan biraz kötü.** Çıkış görününce drone sormadan çıkıyor; model bilinen bir yolu seçince drone o yolu sonuna kadar sürüyor; modelin `hedef` alanı hücredeki etiketlerle sınırlı. 2B'de seed 1–10'da ortalama 20,2 hamle (Trémaux 23,0), seed 11–30'da 24,6 (Trémaux 25,4). Aynı otomatik hamlelerle "önce YENİ, yoksa en yakın GEZİLDİ" diyen LLM'siz bir kural 30 labirentte 22,4 hamle yaptı, model 23,2. Webots'ta demo dünyası 15 hamle (en kısa yol 11; eski istemle 55), yedek dünya 16 hamle (en kısa yol 12; eski istemle 44) sürdü. Laptopta demo dünyası 17 hamle sürdü: model bilinen bir çıkmaza yeniden girdi.
- **Son sürümde tamamen gezilmiş kollar modele sorulmuyor.** Model artık bilinen bir çıkmaza yeniden giremiyor. 30 labirentte ortalama 22,3 hamle (Trémaux 24,6, basit kural 22,4); güvenlik katmanı hiç devreye girmedi. Düşüşün çoğu şans: 30 labirentin 21'inde yol aynı kaldı, değişenlerin çoğunda model eşit etiketli iki seçenekten öbürünü seçti. Webots'ta demo dünyası yine 15, yedek dünya 18 hamle. Laptopta demo dünyası 41 sn'de çözüldü (hamle sayısı kaydedilmedi). Etiketleri, çıkışa çıkmayı, yol takibini ve elemeyi kod yapıyor; README'de bu açıkça yazıyor.
- **Tarayıcı sürümü** ([`labirent_drone/web/`](labirent_drone/README.md#tarayıcı-sürümü-66-labirent-düzenleyici)): 6×6 tahtada duvar konur, başlangıç ve bitiş seçilir ya da rastgele çözülebilir bir labirent üretilir. Kararı aynı kod verir; 900 koşuda Python sürümüyle adım adım aynı. 10 rastgele 6×6 labirentte model ortalama 33,6 hamle yaptı; LLM'siz kural 24,8, Trémaux 26,6. Farkın çoğu üç labirentten: model iki YENİ yönden bitişin olmadığı kolu seçti. Dil modeli modu için site `sunucu.py` ile bilgisayarda açılmalı, çünkü model ziyaretçinin bilgisayarındaki Ollama'da çalışıyor.
- **Eski sürüm (`llm-kisitli`) neredeyse Trémaux kadar iyi, çünkü işi Trémaux yapıyor.** 2B'de ortalama 24,8 hamle; Webots'ta iki dünyada da en kısa yol.
- **Eski istemle daha büyük model düzeltmedi.** `qwen2.5:7b`, denenen üç labirentin hiçbirinde 50 hamlede çıkışa varamadı. Etiketli istem ve sonraki sürümler 7B ile denenmedi.

**Hızlı başlangıç (Windows, Webots R2023b kurulu):**

```powershell
ollama pull qwen2.5:3b
cd C:\webots-ws\webots-insans-g-re-\labirent_drone
powershell -ExecutionPolicy Bypass -File .\demo.ps1 -Model qwen2.5:3b
```

Tarayıcı sürümü (Ollama açıkken; tarayıcıda http://127.0.0.1:8000 açılır):

```powershell
C:\webots-ws\venv\Scripts\python.exe C:\webots-ws\webots-insans-g-re-\labirent_drone\web\sunucu.py
```

Kurulum ayrıntıları, ekrandaki yazıların anlamı, istemin tamamı ve sorun giderme: [labirent_drone/README.md](labirent_drone/README.md).

## Güreş projesi (yarım)

Repo, Cyberbotics'in IROS 2023 insansı robot güreşi yarışmasının şablonundan oluşturuldu. Kökteki `controllers/`, `worlds/`, `protos/` ve `plugins/` klasörleri şablondan geliyor. Şablonun orijinal README'si [README_yarisma.md](README_yarisma.md) dosyasında.

Yapılanlar:

- **Aşama 0–1:** Tasarım ve kurulum notları: [docs/tasarim.md](docs/tasarim.md) ve [docs/kurulum.md](docs/kurulum.md).
- **Aşama 2:** Resmi dosyalara dokunmadan yerel maç koşturan test altyapısı: [local_test/](local_test/README.md).

Yapılmayan: robot controller'ı. `controllers/participant/participant.py` ve `participant.json` şablondaki hâliyle duruyor.

Not: `.github/workflows/trigger.yml`, `main` dalına kökteki `controllers/` altında değişiklik içeren bir push gelince repoyu webots.cloud üzerinden yarışmaya gönderir. `labirent_drone/` altındaki değişiklikler bunu tetiklemez.

## Geliştirme ve yapay zekâ kullanımı

Kod, Hasan Cömert'in hesabından açılan Claude Code (Anthropic) oturumlarında yazıldı. Bu yüzden commit'lerin yazarı "Claude" görünüyor. Her commit mesajının sonundaki `Claude-Session` satırı, o commit'in yapıldığı oturumun bağlantısı.

Ekipte iş bölümü:

- **Hasan Cömert** oturumları yürüttü: ne yapılacağını ve kararları belirledi, laptopta Webots ve Ollama kurulumunu ve demo koşularını yaptı, koşuların sonuçlarını ve ekran görüntülerini oturuma getirip geri bildirim verdi.
- **Hüseyin Baturalp Yiğit** ile genel olarak fikir alışverişi yapıldı: yöntem bulmak için birlikte tartışıldı, Hüseyin geri bildirim verdi.

## Repo düzeni

```text
labirent_drone/        ödev projesi: drone, LLM karar katmanı, araçlar, testler, ölçümler
controllers/           güreş: yarışma şablonunun controller'ları (participant şablondaki gibi)
local_test/            güreş: yerel maç altyapısı (Aşama 2)
docs/                  güreş: tasarım ve kurulum notları
worlds/, protos/, plugins/, preview/   güreş: yarışma şablonu
README_yarisma.md      yarışma şablonunun orijinal README'si
```
