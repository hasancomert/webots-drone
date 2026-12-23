# Tasarım: Labirentten çıkışı bulan drone (Webots + yerel LLM)

Tarih: 2026-12-14. Kullanıcının onayladığı tasarımın yazılı hâli. "Benim kararım" diye işaretli satırları uygulamada ben belirledim; değiştirilebilir.

## Güncelleme (2026-12-23): tamamen gezilmiş kollar sorulmuyor

Yol takibi sürümüyle laptopta demo dünyası 17 hamle sürdü. Model (0,3) hücresinde GEREKSİZ etiketli kuzeyi seçip bilinen (0,4) çıkmazına ikinci kez girdi; döngü koruması iki hamle sonra drone'u güneye gönderdi. Aynı istemle geliştirme ortamında model güneyi seçmişti: `temperature` 0 iken GPU'daki sayısal farklar cevabı değiştirdi. 2B'de de 30 labirentin 3'ünde GEREKSİZ bir yön seçilmişti. Değişenler:

- **Tamamen gezilmiş kola açılan yön sorulmaz** (`guvenlik.gereksiz_mi`, `guvenlik.yararli_yonler`). O yönden, bulunulan hücreye dönmeden, ne keşfedilmemiş bir yere ne de bilinen bir çıkışa varılamıyorsa çıkış orada olamaz; yön duvar gibi elenir. Bütün yönler böyle görünürse hiçbiri elenmez. Ölçümlerin doğru olduğu varsayılır.
- **Tek yön kalırsa sormadan gidilir** ("Otomatik"; durum satırında "öbür yollar tamamen gezildi"). Seçenekler satırında elenen yön "… tamamen gezildi, sorulmadı" diye yazar.
- **Trémaux elemesi değil.** Yalnız çıkışın olamayacağı yönler elenir; YENİ ile GEZİLDİ, iki YENİ ya da iki GEZİLDİ arasındaki seçim modelde kalır. İstem değişmedi.
- `Pilot(..., gereksizi_ele=False)` eski davranışı verir; istem deneyi aracı kayıtlı koşuları böyle tekrar oynatır.

Sonuç (2B): seed 1–10'da yine 20,2 hamle, seed 11–30'da 23,4 (önce 24,6); 30 labirentte 22,3 (Trémaux 24,6, basit kural 22,4). GEREKSİZ seçim ve güvenlik katmanı hamlesi 3'ten 0'a indi. Modelin kararı seed 1–10'da 169'dan 119'a indi. 30 labirentin 21'inde yol aynı kaldı; ortalamadaki düşüşün çoğu, liste kısalınca modelin eşit etiketli seçeneklerden başkasını seçmesinden, yani şanstan. Ayrıntılar `../README.md` içinde.

## Güncelleme (2026-12-22, ikinci): otomatik çıkış, yol takibi, sınırlı hedef

Etiketli istemle laptopta demo dünyası 23 hamle sürdü. Ekran görüntüsünden çıkarılan hamle dizisinde model görünen çıkışı seçmedi ve iki kez bilinen bir çıkmaza (GEREKSİZ) yeniden girdi. 2B kayıtlarında da hatalar geri dönüşte toplanıyordu. YENİ bir yön varken 179 kararın hepsi doğruydu. YENİ ve ÇIKIŞ yokken 56 kararın 12'sinde model GEREKSİZ yönü seçti; bu 12 kararın hepsinde `hedef`e hücrede olmayan "YENİ"yi yazdı. Değişenler:

- **Çıkış görününce sormadan çıkılır** (`pilot.py`). `klasik` ve `llm-kisitli` bunu zaten yapıyordu.
- **Yol takibi.** Model GEZİLDİ bir yönü seçerse drone o yoldan en yakın keşfedilmemiş yere kadar sormadan gider (`guvenlik.yon_rotasi`); orada model yeniden sorulur. `Pilot(..., yol_takibi=False)` eski davranışı verir; eski kayıtları tekrar oynatmak için.
- **`hedef` şeması hücredeki etiketlerle sınırlı** (`karar.hucre_etiketleri`). Yön seçenekleri değişmedi; GEREKSİZ yön hâlâ seçilebilir. Kayıtlı 46 geri dönüş durumunda doğru tür 21'den 36'ya çıktı (`tools/istem_deneyi.py --geri-donus`).
- **`temperature` 0** (önceden 0,2).
- **Ekran:** başlık "Kararları LLM veriyor · model: …"; yol takibinde hareket satırına "seçilen yere gidiyor" eklenir.

Sonuç (2B): seed 1–10'da ortalama 20,2 hamle (Trémaux 23,0), seed 11–30'da 24,6 (Trémaux 25,4); 30 labirentin hepsinde bütçe dolmadan. Aynı otomatik hamlelerle LLM'siz basit bir kural 30 labirentte 22,4 hamle yaptı (model 23,2). Modelin kararı bununla daralıyor: esasen hangi YENİ yöne gidileceği ve geri dönerken hangi GEZİLDİ yolun seçileceği. Ayrıntılar `../README.md` içinde.

## Güncelleme (2026-12-22): etiketli istem, döngü koruması, görünüm

Gerçek modelle ölçümde tam yetkili 3B model 10 labirentin hiçbirinde 50 hamlede çıkamadı (ortalama 64,6 hamle). Model istemdeki sayıları karşılaştıramıyor, çoğunlukla listedeki ilk yönü alıyordu. Değişenler:

- **İstem etiketli.** Her yön haritadan çıkan bir etiketle yazılır: ÇIKIŞ, YENİ, GEZİLDİ, GEREKSİZ. Etiketleri `guvenlik.yon_bilgisi` bulur (bilinen geçitler üzerinde, bulunulan hücreye dönmeden BFS). Koridor uzunluğu, geçit sayısı, dış duvara uzaklık ve son hamleler istemden çıktı. Seçenek elenmez.
- **Cevap önce hedef etiketi, sonra yön:** `{"hedef": "...", "yon": "..."}`.
- **İstemde bir ipucu cümlesi var:** "Çıkış yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir." Önceki güncellemedeki "istem algoritma kuralı vermez" ilkesinden bir adım geri; README'de açıkça yazıldı.
- **Döngü koruması 2, 4 ve 6 hamlelik kapalı tekrarları yakalar.**
- **Görünüm:** ana ışık tepeden, gölge kameradan uzağa; labirent tabanı ve hücre çizgileri; duvar başlıkları; drone'a bağlı turuncu halka (yalnız görsel).

Sonuç (2B, 10 labirent): ortalama 29,2 hamle, 9 labirentte bütçe dolmadan çıktı. Trémaux 23,0. Ayrıntılar `../README.md` içinde.

## Güncelleme (2026-12-18): geri bildirimden sonra

Not geri bildiriminde iki ana eleştiri vardı:

- "Trémaux yönleri eliyor, LLM yalnız eşit kalanlar arasından seçiyor; çıkış LLM'siz de garanti."
- "Gerçek LLM ile tek bir koşu yok."

Tasarım bu yüzden şöyle değişti:

- **Kararı LLM veriyor.** LLM, iki ya da daha çok açık yönü olan her hücrede bütün açık yönler arasından seçer; geldiği yön de seçeneklerde. Trémaux artık karar vermez, yalnız hafıza tutar: ziyaret ve geçiş sayıları.
- **Çıkış garantisi güvenlik katmanında.** Katman yalnız şu durumlarda seçer: cevap geçersiz ya da geç; drone iki hücre arasında gidip geliyor; 2·n² hamlelik bütçe doldu. Seçimi en yakın keşfedilmemiş yöne doğrudur (`guvenlik.py`).
- **İstem algoritma kuralı vermez.** Amaç ve bilinenler anlatılır: çıkış, ziyaret ve geçiş sayıları, geldiği yön, koridor uzunluğu, dış duvara uzaklık.
- **Varsayılan süre sınırı 10 sn.** 3 sn, CPU'da çalışan 3B modelin cevap süresine yetmiyordu: geliştirme ortamında medyan 3,0 sn, en kötü 9,0 sn (2B değerlendirme, 382 karar).
- **Cevap varsayılan olarak yalnız yön.** 3B modelin Türkçe gerekçeleri çoğu zaman anlamsızdı. Gerekçe isteğe bağlı (`LABIRENT_GEREKCE=1`).
- **Eski davranış `llm-kisitli` modunda duruyor.** Karşılaştırma için tutuldu. Aşağıdaki "Karar (Trémaux + LLM)" bölümü artık bu modu anlatıyor.

Aşağıdaki metin ilk tasarımdır (2026-12-14) ve değiştirilmedi.

## Amaç

Ders projesi. Hoca öğrencinin ekranına yaklaşık 1 dakika bakacak. Bu sürede şunlar net görünmeli:

1. Drone, haritasını bilmediği bir labirentin içine bırakılıyor.
2. Kendi sensörleriyle yol bulup çıkıştan çıkıyor.
3. Kavşaklarda kararı yerel bir dil modeli (LLM) veriyor, gerekçesi ekranda okunuyor.
4. LLM kötü bir şey yapsa da drone yine çıkıyor.

Sunum yok. Görsel olarak düzgün ve güvenilir çalışan bir demo yeterli. Süre 3 gün.

## Hedefler

- Webots'ta gerçek bir drone modeli (Crazyflie) labirentte uçar ve çıkışı bulur.
- LLM kavşaklarda karar verir. Kararı ve tek cümlelik gerekçesi 3D görüntünün üstünde yazar.
- Klasik algoritma (Trémaux) çıkışı garanti eder. LLM hep bu algoritmanın izin verdiği seçenekler arasından seçer.
- Demo tek komutla açılır ve yaklaşık 1 dakikada biter.

## Hedef olmayanlar

- LLM'in klasik algoritmadan "daha iyi" olduğunu kanıtlamak. Demo bunu iddia etmez.
- Gerçekçi konum kestirimi (SLAM). Konum simülatörün GPS'inden gelir; raporda varsayım olarak yazılır.
- Kameradan görüntü işleme.
- Tarayıcı arayüzü. Arkadaş grubunun projesi (MuJoCo + tarayıcı) ile karışmaması için her şey Webots penceresinde.

## Kısıtlar

- Webots R2023b. Kullanıcının laptopunda kurulu: Windows, RTX 4060, Python 3.10 sanal ortamı (`C:\webots-ws\venv`).
- Controller yalnız standart kütüphane ve numpy kullanır (sanal ortamda var). Ek paket yok.
- LLM: kullanıcının laptopunda Ollama, küçük bir model. Model adı laptopta ölçülerek seçilir.
- Geliştirme ortamında (bulut container) GPU ve Ollama yok. LLM yerine sahte bir karar verici kullanılır, gerçek LLM laptopta denenir.
- Arkadaş grubunun kodu kullanılmaz.
- Kod, kullanıcının isteğiyle güreş projesinin reposunda kendi klasöründe durur (`labirent_drone/`, ayrı bir Webots projesi). Güreş dosyalarına dokunulmaz.

## Yaklaşımlar

| Yaklaşım | Artısı | Eksisi | Karar |
|---|---|---|---|
| **Webots + Crazyflie** | Kurulu; gerçek drone modeli ve fizik; Bitcraze'in MIT lisanslı uçuş kontrolcüsü hazır; arkadaş projesinden belirgin farklı | Uçuş ayarı ve 3D görünüm için zaman gerekir | **Seçildi** |
| Tarayıcıda 3D (Three.js) | Görsel kontrol tam | Arkadaş projesine benzer görünür; fizik yok | Elendi |
| 2D pygame | En hızlı | Drone gibi görünmez, zayıf demo | Elendi |

## Tasarım

### Labirent

- Bir sayıdan (seed) üretilen N×N ızgara.
  - Önce geri izlemeli rastgele DFS ile mükemmel labirent kurulur.
  - Sonra birkaç iç duvar kaldırılıp döngü eklenir. Döngü olunca Trémaux'nun "geri dön" kuralı da görünür.
- **Başlangıç:** orta hücre. Drone labirentin içine bırakılır.
- **Çıkış:** başlangıca yol mesafesi en uzak kenar hücresinin dış duvarındaki açıklık.
- **Ölçüler (benim kararım):** demo için 5×5, hücre 0,6 m, duvar yüksekliği 0,5 m, uçuş irtifası 0,3 m.
- Üretici bir Webots dünyası (`.wbt`) yazar: duvarlar, zemin, çıkış işareti, başlangıç pedi, drone ve kamera açısı.

### Drone ne biliyor?

- **Bildikleri:** labirentin dış sınırı (N ve hücre boyu) ve kendi konumu (GPS).
- **Bilmedikleri:** iç duvarlar. Bunları her hücre merkezinde 4 mesafe sensörüyle (en çok 2 m, gürültüsüz) ölçer. Sensör mesafesi yarım hücreden belirgin büyükse o yön açıktır.

### Uçuş

- Bitcraze'in `pid_velocity_fixed_height_controller` kontrolcüsü aynen kullanılır (MIT, başlık korunur).
- Üstüne konum için P-denetleyici eklenir: hücre merkezine doğru hız komutu, hız sınırlı.
- **Yön (benim kararım):** drone yönünü değiştirmez, hep doğuya bakar. Böylece sensörler doğrudan pusula yönlerine karşılık gelir.

### Karar (Trémaux + LLM)

- İşaretler geçitlerin uçlarına konur, Wikipedia'daki kurallarla:
  1. Yalnız az önce geçilen giriş işaretliyse ya da hiçbir giriş işaretli değilse işaretsiz bir giriş seçilir.
  2. Başka girişler işaretliyse ve geldiği giriş iki kez işaretli değilse geldiği yoldan geri döner.
  3. Hiçbiri olmazsa en az işaretli girişlerden biri seçilir.
- **Çıkış kuralı:** bulunulan hücrede dış duvara açılan bir taraf varsa doğrudan çıkılır.
- **LLM'e sorulan durum:** kurallar birden fazla seçeneğe izin veriyorsa ("herhangi biri" denen yerler). Seçenek tek ise karar otomatiktir.
- **LLM'e giden bilgi:**
  - konum ve labirent boyutu,
  - her seçenek için: komşu hücreye kaç kez gidildiği, sensörün o yönde ne kadar açık koridor gördüğü ve dış duvara kaç hücre kaldığı,
  - son hamleler.
- **LLM'in cevabı:** JSON `{"gerekce": "...", "yon": "..."}`. `yon` alanı JSON şemasıyla yalnız izinli seçeneklerle sınırlıdır.
- **Yedek:** cevap geçersizse ya da süre aşılırsa (benim kararım: 3 sn) Trémaux kendi seçer. Ekranda "Yedek" yazar.
- LLM düşünürken drone havada bekler. İstek ayrı bir thread'de gider, simülasyon durmaz.

### Ekran

- **Sol üst (Webots etiketleri, `setLabel`):** hücre, durum ("LLM düşünüyor…"), karar ve gerekçe, karar süresi.
- **Sağ üst:** süre ve karar sayaçları (LLM, yedek, otomatik).
- **Zemin:** geçilen geçitler renkli şeritle boyanır. Bir kez geçilen mavi, iki kez geçilen kırmızı. Trémaux işaretleri bu sayede gözle görünür.
- **Sonda:** büyük yazıyla "ÇIKIŞ BULUNDU", süre ve karar sayıları. Drone dışarı çıkıp iner.

### Çalıştırma

- **Demo:** laptopta tek komut. Webots demo dünyasıyla açılır.
  - Kontrolcü modeli başta ısıtır, ilk cevap yavaş gelmesin diye.
  - Mod (llm / klasik), model adı ve süre sınırı controller argümanlarından ya da ortam değişkenlerinden okunur.
- **Container'da toplu test:** Webots görüntüsüz, klasik ve sahte-LLM modlarında birçok labirent koşar. Hepsinde çıkış bulunmalı. Sonuç CSV'ye yazılır.

## Uygulayana bırakılanlar

- Kamera açısı, renkler, etiket yerleşimi.
- Hız sınırı ve varış toleransları (uçuş kararlılığına göre).
- Demo labirentinin seed'i: 1 dakikaya sığan, en az 3–4 LLM kararı olan bir labirent.

## Kaynaklar

- Wikipedia, "Maze-solving algorithm", Trémaux bölümü: <https://en.wikipedia.org/wiki/Maze-solving_algorithm>
- Webots R2023b Crazyflie modeli ve örnek controller'ı (MIT): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/projects/robots/bitcraze/crazyflie/protos/Crazyflie.proto>
- Webots R2023b Supervisor belgesi (`wb_supervisor_set_label`): <https://raw.githubusercontent.com/cyberbotics/webots/R2023b/docs/reference/supervisor.md>
