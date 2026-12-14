# Yerel test altyapısı (`local_test/`)

Resmi dosyalara dokunmadan maç koşturur:

1. Her maç için `_runs/` altında geçici bir Webots projesi kurulur.
2. Maç görüntüsüz oynanır.
3. Sonuç `results/matches.csv` dosyasına bir satır olarak eklenir.

## Hızlı başlangıç

Komutları depo kökünden, controller'ların kullandığı Python ile çalıştırın.

Windows (PowerShell):

```powershell
cd C:\webots-ws\webots-insans-g-re-
# 1) Webots'u bulabiliyor mu, proje kuruluyor mu? (Webots başlatılmaz)
C:\webots-ws\venv\Scripts\python.exe local_test\run_matches.py --participant alice --opponent bob --dry-run
# 2) Tek maç, görüntüsüz
C:\webots-ws\venv\Scripts\python.exe local_test\run_matches.py --participant alice --opponent bob --n 1
# 3) Aynı maçı pencerede izle (bitince pencereyi kapatın)
C:\webots-ws\venv\Scripts\python.exe local_test\run_matches.py --participant alice --opponent bob --gui
```

Linux (bulut container'ı):

```bash
/opt/wrestling-venv/bin/python local_test/run_matches.py --participant working --opponent all --n 10
```

Webots bulunamazsa yolunu verin. Varsayılan kurulumda yol şöyledir:

```
--webots "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe"
```

## Dosyalar

| Yol | Ne |
|---|---|
| `worlds/wrestling_local.wbt` | Resmi world'ün kopyası. Tek fark: hakemin controller'ı `referee_local`. |
| `referee_local/referee_local.py` | Resmi hakemin kopyası. Kural kodu aynı; eklenen satırlar `# LOCAL` ile işaretli. Sonucu JSON'a yazar, maç bitince Webots'u kapatır. |
| `opponents/` | Altı örnek rakibin değiştirilmemiş kopyaları. Ayrıntı: `opponents/README.md`. |
| `run_matches.py` | Maçları koşturan script. |
| `harness/` | Script'in modülleri: `specs.py` controller seçer, `project.py` projeyi kurar, `webots.py` Webots'u bulur ve başlatır, `results.py` CSV satırını ve özeti üretir. |
| `tests/` | Birim testleri. Webots gerekmez. |
| `results/` | CSV sonuçları. Git'e eklenir. |
| `_runs/` | Maç başına log ve JSON. Git'e eklenmez. |

## Controller seçimi

`--participant` ve `--opponent` şu biçimleri alır:

- `working`: bu checkout'taki `controllers/participant`. Commit'lenmemiş değişiklik varsa sürüm `-dirty` ekiyle yazılır.
- `ref:<git-ref>`: bir commit ya da tag'deki `controllers/participant`, ör. `ref:v1`.
- `alice`, `bob`, `charlie`, `david`, `eve`, `fatima`: örnek rakipler. `--opponent all` altısını sırayla oynatır.
- Bir klasör yolu: içinde `participant.py` olan herhangi bir klasör.

Kırmızı robot her zaman participant, mavi robot opponent. Hakem eşitlikte maviyi kazandırır.

## Seçenekler

| Seçenek | Varsayılan | Açıklama |
|---|---|---|
| `--n` | 1 | Rakip başına maç sayısı. |
| `--speed fast` / `realtime` | `fast` | `realtime` resmi koşudaki gibi gerçek zamanlı oynatır (aşağıya bakın). |
| `--sync` | kapalı | Robotları senkron yapar; aynı maç her seferinde aynı sonucu verir. Resmi koşulları temsil etmez, hata ayıklama içindir. |
| `--referee local` / `official` | `local` | `official` resmi hakemi kullanır. Sonuç stdout'tan okunur; düşme gibi ek sütunlar boş kalır. |
| `--parallel` | 1 | Aynı anda koşan maç sayısı. |
| `--gui` | kapalı | Webots penceresi açılır, maç gerçek zamanlı izlenir. Maç bitince pencereyi siz kapatırsınız. |
| `--traj` | kapalı | Kafa konumlarını 10 Hz ile `traj.csv` olarak kaydeder. |
| `--timeout` | 900 | Saniye cinsinden. Aşılırsa Webots süreç ağacıyla kapatılır. |
| `--start-delay` | 3 | Hakem başlamadan önce gerçek zamanda bekler. Resmi CI hakemi de 3 sn bekliyordu. |
| `--webots` | otomatik | Webots çalıştırılabilir dosyasının yolu. |
| `--out` | `local_test/results/matches.csv` | Satırlar bu dosyaya eklenir. |
| `--keep` | kapalı | Geçici projeyi silmez. |
| `--label` | işletim sistemi | CSV'deki makine etiketi. |
| `--dry-run` | kapalı | Projeyi kurar ve komutu yazar, Webots'u başlatmaz. |

Ctrl+C çalışan Webots süreçlerini de kapatır.

## CSV sütunları

- **Kimlik:** `run_id`, `match`, `date_utc`, `label`, `participant`, `participant_version`, `opponent`, `opponent_version`, `speed`, `sync`, `referee`, `parallel`, `webots_exit`.
- **Sonuç:**
  - `status`: ok, incomplete, timeout, error ya da cancelled.
  - `winner`: participant ya da opponent; `participant_won`: 1 ya da 0.
  - `reason`: ko ya da coverage; `both_ko`: iki taraf aynı anda KO mu.
  - `end_time_s`: maçın bittiği simülasyon saniyesi.
- **İki taraf için ayrı:**
  - `coverage_*`
  - `ko_max_ms_*`: KO sayacının ulaştığı en yüksek değer
  - `falls_*`: kafanın 0,45 m'nin altına kaç kez indiği
  - `down_s_*`: kafanın 0,45 m'nin altında geçirdiği süre
  - `left_ring_*`: kafa ringin karesinden çıktı mı
- **Hız:** `wall_s` maçın gerçek süresi, `rt_factor` simülasyon saniyesi bölü gerçek saniye.
- **`note`:** hata açıklaması ve log yolu.

## Resmi koşulla farklar

Sonuçları yorumlarken bunları göz önünde tutun:

1. **Hız modu.**
   - Resmi koşucu Webots'u `--mode=fast` ile başlatıyor (competition-record-action@v1, `metascript/animation.py` L190–191).
   - Ama kayıt için world'e eklediği `animator` supervisor'ı simülasyonu 2 sn duraklatıp real-time moda alıyor (`metascript/animator/animator.py` L36–38). Bu yüzden resmi maçlar gerçek zamanlı oynandı.
   - `--speed realtime` bunu taklit eder: yerel hakem başta `simulationSetMode(REAL_TIME)` çağırır.
   - `--speed fast` daha hızlıdır ama controller'a simülasyon saniyesi başına daha az gerçek zaman kalır. Asenkron modda bu, adım kaçırmayı artırabilir.
2. **Controller'ların yeri.**
   - Resmi koşuda her controller ayrı Docker'da, kendi CPU çekirdekleriyle çalıştı (`webots.yml`: `cpus: 3`, `memory: 6g`).
   - Yerelde Webots iki controller'ı aynı makinede başlatır.
   - `--parallel` arttıkça CPU paylaşılır, asenkron maçların sonucu değişebilir.
3. **Ortak klasörler.**
   - Yerelde iki taraf da şablondaki `controllers/utils` ve `controllers/motions` klasörlerini kullanır.
   - Resmi koşuda her controller kendi deposunun klasörlerini kullanıyordu. Bilinen tek fark `opponents/README.md`'de yazılı.

## Doğrulanan Webots seçenekleri

Kaynak: Webots R2023b kılavuzu, "Starting Webots" sayfası [1].

| Seçenek | Belgedeki açıklama |
|---|---|
| `--mode=<mode>` | "Choose the startup mode, overriding application preferences. The &lt;mode&gt; argument must be either pause, realtime or fast." |
| `--no-rendering` | "Disable rendering in the main 3D view." |
| `--minimize` | "Minimize the Webots window on startup." Ayrıca: "Note that Webots automatically uses the `Fast` mode when `--minimize` is specified." |
| `--batch` | "Prevent Webots from creating blocking pop-up windows." |
| `--stdout`, `--stderr` | "Redirect the stdout of the controllers to the terminal." / "Redirect the stderr of the controllers to the terminal." |
| `--port` | "Change the TCP port used by Webots (default value is 1234)." |

Script'in kullandığı supervisor fonksiyonları [2]:

- **`simulationQuit(status)`:** "quits Webots, as if one was using the menu `File / Quit Webots`". Webots'un çıkış kodu `status` olur.
- **`SIMULATION_MODE_REAL_TIME`:** "The simulation is running as close as possible to the real-time."

## Doğrulama (2026-12-14, bulut container'ı)

Makine: 4 vCPU, GPU yok (Mesa llvmpipe). Bütün satırlar `results/asama2.csv` dosyasında.

| Kontrol | Komut | Sonuç |
|---|---|---|
| Birim testleri | `python -m unittest discover -s local_test/tests` | 66 test, hepsi geçti. |
| Determinizm | `--participant alice --opponent david --n 2 --sync` | İki maç bütün sütunlarda birebir aynı. David, Alice'i ringden itti: 27,64. saniyede KO. Coverage 0.12339963818938084'e 1.914435412903078. |
| Determinizm, kameralı rakip | `--participant alice --opponent fatima --n 2 --sync --parallel 2` | İki maç, süre ve hız dışında (×0,497 ve ×0,478) bütün sütunlarda aynı; 2 paralel yük de sonucu değiştirmedi. Coverage 0.004935262485347468'e 0.48473878676221793. Asenkron baz çizgide fatima ortalama 0,753 almıştı. Yani `--sync` hata ayıklarken aynı maçı tekrar üretmek için; performans ölçümü asenkron yapılmalı. |
| Resmi hakemle aynı karar | Aynı maç, `--referee official` | Resmi hakem de `Red is KO. Blue wins!` yazdı. |
| Resmi hakemle aynı sayılar | `--participant alice --opponent bob --sync`, sonra aynısı `--referee official` ile | İki hakem de `Blue wins coverage: 0.5332724335564977 >= 0.004935262485347468` verdi; yerel hakemin JSON'u da aynı sayıları içeriyor. |
| Real-time modu | `--participant alice --opponent bob --speed realtime` | Hız ×0,956. Aynı maç fast modda ×1,698 hızla oynanmıştı. Sonuç ikisinde de aynı: bob coverage ile kazandı (0,533'e 0,005). |

### Baz çizgisi: pasif robot (alice) altı rakibe karşı

Komut: `--participant alice --opponent all --n 2 --parallel 2` (fast, asenkron). Alice yerinden kıpırdamaz, yani bu tablo rakiplerin pasif bir robota ne yaptığını gösteriyor.

| Rakip | Alice W-L | KO ile | Coverage (alice / rakip) | Hız |
|---|---|---|---|---|
| alice | 2-0 | - | 0,005 / 0,005 | ×1,80 |
| bob | 0-2 | - | 0,005 / 0,534 | ×1,76 |
| charlie | 1-1 | 1 KO galibiyeti, 1 KO yenilgisi | 0,429 / 1,680 | ×1,26 |
| david | 0-2 | 2 KO yenilgisi | 0,124 / 1,915 | ×1,38 |
| eve | 0-2 | - | 0,005 / 0,487 | ×0,37 |
| fatima | 0-2 | - | 0,005 / 0,753 | ×0,56 |

Okuma notları:

- **David ve charlie** pasif robotu ringden itip KO yapabiliyor (27–28. saniyede). İten robot da her seferinde ringin dışına çıktı ve çoğunlukla düştü (5 satırın 4'ünde). Yine de kazandı, çünkü hakem KO sayacını yalnızca kafası rakibinkinden alçakta olan robot için işletiyor (`left_ring_*`, `falls_*`, `ko_max_ms_*` sütunları).
- **Charlie düşünce kalkamıyor.** Kaybettiği maçta iki robot da ring içinde düştü; charlie'nin kafası daha alçakta kaldı ve KO oldu.
- **Alice–alice:** kırmızı iki maçı da kazandı. Coverage farkı virgülden sonra 9. hanede. Bu, ayakta durmanın eşitlik kuralına (mavi kazanır) karşı bile güvenli olmadığını gösteriyor.
- **Hız:**
  - Kamerasız maçlar tek başına ×1,7–1,8 hızla oynanıyor. 2 paralelde bazıları ×0,9–1,1'e düştü.
  - Kameralı rakipler (eve, fatima) çok daha yavaş. Eve tek başına ×0,55 hızla oynandı (ayrı koşu), 2 paralelde ×0,37. Yük ortalaması 4 vCPU'da 9'u geçti. Sebep büyük ihtimalle yazılımsal OpenGL (llvmpipe).
  - Container'da kameralı maçları `--parallel 1` ile koşturmak daha doğru.

Ek olarak sahte Supervisor testleri, resmi hakemle yerel hakemin 5 senaryoda aynı çıktıyı verdiğini gösteriyor. Mutasyon denemesi de yapıldı: yerel kopyada ring sınırı 1'den 1,1'e çevrilince iki test kırmızıya döndü.

## Testler

```bash
python -m unittest discover -s local_test/tests
```

Hakem testleri, resmi `referee.py` ile `referee_local.py`'yi sahte bir `controller` modülüyle aynı kafa yörüngelerinde çalıştırır. İki hakemin çıktısının birebir aynı olduğunu kontrol eder. `run_matches.py` testleri gerçek Webots yerine sahte bir çalıştırılabilir dosya kullanır; bu testler Windows'ta atlanır.

## Kaynaklar

1. Webots R2023b, Starting Webots: https://github.com/cyberbotics/webots/blob/R2023b/docs/guide/starting-webots.md
2. Webots R2023b, Supervisor: https://github.com/cyberbotics/webots/blob/R2023b/docs/reference/supervisor.md
3. Webots R2023b, Robot (`synchronization` alanı): https://github.com/cyberbotics/webots/blob/R2023b/docs/reference/robot.md
4. cyberbotics/competition-record-action, `v1` etiketi (commit 2819d19): https://github.com/cyberbotics/competition-record-action. Bu depodaki `.github/workflows/run.yml` bu sürümü kullanıyor.
5. Resmi hakem: `controllers/referee/referee.py` (cyberbotics/wrestling@7670ede).
