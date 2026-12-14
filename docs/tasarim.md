# Tasarım notu: NAO güreş controller'ı

- **Durum:** Aşama 0'da kararlaştırıldı (2026-12-08). Aşamalar ilerledikçe güncellenecek.
- **Kapsam:** Cyberbotics'in IROS 2023 Humanoid Robot Wrestling Competition'ı (NAO, Webots R2023b).

## Amaç

Ders ödevi için şunlar üretilecek:

- çalışan bir controller,
- ölçülmüş yerel sonuçlar,
- bir maç videosu,
- hocaya anlatılabilecek kısa bir rapor.

Resmi sıralamaya girmek şart değil. Resmi değerlendirme büyük ihtimalle kapalı:

- README'ye göre 19 Eylül 2023'teki finalist seçiminden sonra "other teams will not be allowed to run games any more".
- `webots.yml` dosyasında `qualification: 32` yazıyor.
- Maçları organizatörün `self-hosted` runner'ı oynatıyor.

## Kararlar

| Konu | Karar | Neden |
|---|---|---|
| Webots nerede çalışacak | **Hibrit.** Geliştirme ve toplu maçlar Linux bulut container'ında, görüntüsüz ve resmi bayraklarla. Doğrulama seti ve video Windows'ta. | Ayar turları kullanıcıyı beklemeden koşabilir. |
| Repo | Boş repoya şablonun içeriği kopyalandı (`cyberbotics/wrestling@7670ede`). | "Use this template" var olan repoyu doldurmaz, yeni bir repo açar. |
| Yerel testin varsayılanı | Resmi runner'ın bayrakları (`--batch --minimize --mode=fast --no-rendering`) ve `synchronization FALSE`. Toplu testte `--speed fast`; resmiye en yakın ölçüm için `--speed realtime`. | Resmi maçlar gerçek zamanlı oynandı (aşağıda). `fast` daha hızlı ama controller için daha zorlayıcı. |
| Sürümler | v1, v2 ve v3 birer git commit'iyle tanımlanır. Test script'i participant'ı verilen commit'ten kurar. | Her sürüm istendiğinde yeniden oynatılabilsin diye. |
| Python | 3.10, sabit paket sürümleriyle (`local_test/requirements.txt`) | Resmi imaj Ubuntu 22.04 tabanlı, yani Python 3.10. |
| Değişiklik sınırı | Teslim edilen kod yalnız `controllers/participant/` altında (gerekirse `controllers/Dockerfile`). Test altyapısı `local_test/`, belgeler `docs/` altında. Resmi dosyalara dokunulmaz. | Kullanıcının kuralı. |

## Kurallar

Kaynak `controllers/referee/referee.py`. README'den farklı olan yerler **kalın** yazıldı.

- **Maç süresi.** 180 s simülasyon zamanı, `basicTimeStep` 10 ms.
- **KO.** Ölçülen değer kafanın (HEAD_SLOT) konumu.
  - Sayaç 10 ms artar, eğer kafa rakibinkinden alçaksa **ve** şu durumlardan biri geçerliyse: z < 0,45 m, |x| > 1, |y| > 1 ya da z > 1,05.
  - Kafa ringin içinde 0,45 m'nin üstüne çıkınca sayaç sıfırlanır.
  - Kafa rakibinkinden yüksek ama 0,45 m'nin altındaysa sayaç donar.
  - Sayaç 10 s'yi geçerse KO olur.
- **Coverage.** **Formül `sqrt((Xmax−Xmin)² + (Ymax−Ymin)²)`, yani kafanın gezdiği kutunun köşegeni.** README'deki toplama formülü kullanılmıyor. Değer yalnız kafa |x|, |y| < 1 iken güncelleniyor.
- **Eşitlik.** **Mavi (opponent) kazanır.** README "rastgele" diyor. Biz hep kırmızıyız, yani rakibi kesin geçmemiz gerekiyor.
- **Başlangıç.** Biz kırmızıyız, (−0,88, 0) noktasında +x yönüne bakıyoruz. Rakip mavi, (+0,88, 0) noktasında. Ringin kenarı ±1,0'da; bej minder ±0,96'ya kadar, sonra kırmızı şerit geliyor. Ring 5 cm yüksekliğinde.
- **Kullanılamayanlar.** GPS ve supervisor yok (Discussions #101). Robotta InertialUnit ve pusula yok (`protos/Nao.proto`).

## Resmi koşulların tasarıma etkisi

Resmi runner Webots'u şöyle başlatıyor (`cyberbotics/competition-record-action`, `metascript/animation.py` L190):

```
webots --stdout --stderr --batch --minimize --mode=fast --no-rendering
```

**Ama maçlar fiilen gerçek zamanlı oynandı (Aşama 2'de bulundu).** Runner world'e kayıt için bir `animator` supervisor'ı ekliyor (`animation.py` L45–47). Bu supervisor simülasyonu 2 sn duraklatıp `SIMULATION_MODE_REAL_TIME` moduna alıyor (`metascript/animator/animator.py` L36–38). Hakem maç boyunca modu değiştirmiyor. Bu yüzden komut satırındaki `--mode=fast` maç sırasında geçerli değildi.

Controller'lar ayrı Docker'larda çalışıyor (3 CPU, 6 GB). Webots belgesi `synchronization FALSE` için şunu söylüyor: "the simulator runs as fast as possible, without waiting for the controller". Bu yüzden:

1. Controller hafif olmalı. Ağır işlem yaparsa adım kaçırır, çünkü simülasyon onu beklemez.
2. Bütün zamanlama `robot.getTime()` ile yapılmalı. Adım sayısına dayanmak, adım kaçırıldığında zamanlamayı kaydırır.
3. Hareket dosyaları (`Motion`) `wb_robot_step` sırasında oynatılıyor (motion.md), dolayısıyla zamanları simülasyon zamanına göre ilerliyor.
4. Sonuçlar CPU hızına bağlı. Container'dan ve Windows'tan gelen sayılar birebir aynı çıkmaz, bu yüzden her tablo hangi makinede üretildiğini yazacak.

## Mimari

```
controllers/participant/
  participant.py      # giriş noktası ve ana döngü
  participant.json
  wrestler/
    config.py         # eşikler, hızlar
    imu.py            # ivmeölçer (eksen düzeltmesi) + gyro -> eğim, yön (heading)
    fall_manager.py   # düşme algılama + kalkma durum makinesi (tekrar denemeli)
    locomotion.py     # yürüme/dönme arayüzü + odometri
    vision.py         # rakip (mavi parçalar) + ring kenarı (kırmızı şerit)
    localization.py   # (x, y, θ) kestirimi
    strategy.py       # üst seviye durum makinesi
local_test/           # yerel maç altyapısı (Aşama 2)
docs/                 # bu not, kurulum, rapor
```

Şablondaki `controllers/utils` olduğu gibi kullanılabilir. Değiştirmemiz gereken bir şey olursa kopyası `wrestler/` altına alınır.

## Aşamalar ve kabul ölçütleri

| Aşama | Çıktı | Ölçüt |
|---|---|---|
| 1 | Kurulum | Varsayılan maç iki ortamda da oynuyor |
| 2 | `local_test/` | N maç oynanıp CSV'ye yazılıyor; resmi dosyalar değişmemiş |
| 3 (v1) | Ayakta kalma | Alice'e karşı 10 maçta 0 KO. Ek olarak düşme enjeksiyonu testinde (yalnız yerel hakem robotu iter) kalkma başarısı ≥ %90 |
| 4 (v2) | Yürüme ve ringde kalma | Ringden 0 çıkış, coverage rakipten yüksek |
| 5 (v3) | Saldırı | Demolara karşı kazanma oranı v2'den yüksek |
| 6 | Değerlendirme | 3 sürüm × 6 rakip × ≥10 maç; tablo README'de |
| 7 | Resmi push | İsteğe bağlı, kararı kullanıcı verecek |
| 8 | Video | Windows'ta MP4, container'da HTML animasyon |

v1 ölçütüne ek test konmasının nedeni: pasif rakibe karşı robot zaten düşmüyor, yani kalkma kodu hiç çalışmıyor.

## Riskler ve açık konular

- **Container'da kamera yazılımla çiziliyor (llvmpipe).** Kamera kullanan maçlar yavaşlar ve async zamanlama Windows'takinden farklı olur. Aşama 2'de ölçüldü: eve'ye karşı maç tek başına ×0,55, 2 paralelde ×0,37 hızla oynandı; kamerasız maçlar ×1,7–1,8. Kameralı toplu testler container'da sıralı koşturulmalı; gerekirse Windows'ta (RTX 4060) koşturulur.
- **Bob'un `getTime() == 1` koşulu** (float eşitliği) async modda tutmayabilir. Öyle olursa Bob hiç yürümeyebilir. Aşama 2'deki 5 bob maçının hepsinde tuttu (bob yürüdü, coverage ≈0,533); çok yüklü bir makinede kaçma ihtimali yine de var.
- **Fatima'nın yön değiştirme süresi** adım sayısına bağlı (200 adım). Bu süre controller'ın hızına göre değişir.
- **Demo repoları Haziran 2023 tarihli.** Bu yüzden yalnız `controllers/participant/` klasörleri alınıyor. Utils ve motion dosyaları şablondakiyle aynı; tek istisna alice: onun deposunda `utils` yok, `HandWave.motion` dosyasında bir eklem 1.5 yerine 1.49797 rad. Bu fark ihmal edildi.

## Kaynaklar

- <https://github.com/cyberbotics/wrestling> (README, `referee.py`, `webots.yml`, `run.yml`, `Nao.proto`, `WrestlingRing.proto`, `worlds/wrestling.wbt`; commit 7670ede)
- <https://github.com/cyberbotics/competition-record-action/blob/main/metascript/animation.py> ve `metascript/animator/animator.py` (commit 2819d19 = `v1` etiketi; `run.yml` bu etiketi kullanıyor)
- <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/robot.md> (synchronization)
- <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/starting-webots.md> (komut satırı)
- <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/using-python.md> ve <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/guide/preferences.md> (Python)
- <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/motion.md>
- <https://github.com/cyberbotics/wrestling/discussions/101> (GPS yok), <https://github.com/cyberbotics/wrestling/discussions/108> (yerel test)
