# Labirent Drone

Webots'ta bir Crazyflie drone'u [4], iç duvarlarını bilmediği 5×5'lik bir labirente bırakılır ve çıkışı arar. Yol ayrımlarında hangi yöne gideceğine, bilgisayarda Ollama ile çalışan bir dil modeli (LLM) karar verir. Seçeneklere geldiği yön de dahildir.

Tamamen gezilmiş bir kola açılan yön modele sorulmaz. O taraftaki bütün hücreler gezildi ve hiçbirinde çıkış yoktu, yani çıkış orada olamaz; bu yön duvar gibi elenir.

Kod dört durumda modele sormadan hareket eder (ekranda "Otomatik"):

- Çıkmaz sokakta tek yol var: drone geri döner.
- Öbür yönlerin hepsi tamamen gezilmişse drone kalan tek yöne gider.
- Çıkış göründüğünde drone dışarı çıkar.
- Model daha önce gidilmiş (GEZİLDİ) bir yolu seçtiyse drone o yoldan en yakın keşfedilmemiş yere kadar gider; orada model yeniden sorulur.

Bunların dışında kararı model verir; her soruda en az iki yönün ötesinde keşfedilecek yer var. Güvenlik katmanı yalnız şu durumlarda devreye girer:

- Duvarlar ve tamamen gezilmiş kollar modele hiç sunulmaz.
- Cevap geçersizse ya da süre sınırında gelmezse o hamleyi güvenlik katmanı seçer.
- Drone aynı kapalı yolu üst üste iki kez gidiyorsa (2, 4 ya da 6 hamlelik döngü) bir sonraki hamleyi güvenlik katmanı seçer.
- 2·n² hamlelik bütçe (5×5'te 50) dolarsa çıkışa kadar güvenlik katmanı sürer.

![Demo dünyasında modelin bir kararı](docs/ekran_llm.jpg)

*Demo dünyası, `qwen2.5:3b`, son sürümle Webots koşusundan ekran görüntüsü (geliştirme ortamında, GPU'suz). 11. hamlede model (0,2) hücresinde GÜNEY'i seçti. Mavi satır modelin kararı ve süresi; altındaki satır, seçilen yönün istemdeki etiketi: YENİ, yani hiç gidilmemiş hücre. Seçeneklerde KUZEY yok: (0,3)–(0,4) kolu tamamen gezildi, çıkış orada olamaz. Zemindeki mavi çizgi bir kez, kırmızı çizgi iki kez geçilen koridor: drone (0,4) çıkmazına bir kez girip döndü. Drone'u turuncu halka gösterir; altındaki gri disk zemindeki yeridir.*

## Tarayıcı sürümü: 6×6 labirent düzenleyici

![Sitede dil modelinin bir koşusu](docs/site_llm.jpg)

*Sitenin varsayılan labirentinde (rastgele, tohum 10) `qwen2.5:3b` ile bir koşu, geliştirme ortamında (GPU'suz). Drone 29 hamlede bitişe vardı, en kısa yol 15 hamle. Kararların 18'ini model verdi, 11 hamle otomatikti, güvenlik katmanı devreye girmedi. Mavi kare bir kez, kırmızı kare birden çok gezilen hücre; gri hücrelere hiç girilmedi. Sarı H başlangıç, yeşil bayrak bitiş.*

`web/` klasöründe aynı drone'un tarayıcıda çalışan, fiziksiz bir sürümü var.

- **Duvar:** 6×6'lık tahtada iki hücre arasındaki herhangi bir kenara tıklayınca duvar konur ya da kalkar. Kenarlar boyunca sürükleyerek de çizilir. Dış duvarlar hep kapalı.
- **Başlangıç ve bitiş:** Araç çubuğundan seçilip bir hücreye tıklanır. Biri öbürünün üstüne konursa ikisi yer değiştirir.
- **Rastgele labirent:** Her basışta çözülebilir bir labirent üretir. Önce her hücreye ulaşan döngüsüz bir labirent kurulur (rastgele DFS), sonra 3 duvar daha kaldırılıp döngü açılır. Bitiş, başlangıca en uzak hücrelerden biri olur. İstenirse başlangıç ve bitiş yerinde kalır.
- **Çözülebilirlik:** Her değişiklikte en kısa yol hesaplanır (BFS). Bitişe yol yoksa tahtanın altında "Bitişe yol yok" yazar ve Başlat kapanır.
- Geri al (Ctrl+Z), klavyeyle düzenleme, duraklatma, tek adım ve dört hız var. Labirent tarayıcıda saklanır.

Kararı üç yöntemden biri verir: **Dil modeli** (Ollama'daki model), **Kural** (LLM yok: en yakın keşfedilmemiş yere gider; aşağıdaki tablolardaki "basit kural") ya da **Trémaux**. Karar panelinde drone'un o hücrede gördüğü, modele sunulan seçenekler ve kararın kaynağı yazar. Karar günlüğünde modele giden istem ve modelin cevabı açılabilir.

**Çalıştırmak (Windows).** Ollama açık ve `qwen2.5:3b` yüklü olmalı. Python'un standart kütüphanesi yeter:

```powershell
C:\webots-ws\venv\Scripts\python.exe C:\webots-ws\webots-insans-g-re-\labirent_drone\web\sunucu.py
```

Tarayıcıda <http://127.0.0.1:8000> açılır. "Dil modeli"ni seçip "Bağlantıyı dene"ye bas. Kapatmak için komut penceresinde Ctrl+C.

**Model sitede değil, bilgisayarda çalışıyor.** Site, sayfayı açan bilgisayardaki Ollama'ya istek atar. Ollama da her adresten açılan sayfaya cevap vermiyor. Bu ortamda Ollama'ya, farklı adreslerden açılmış bir sayfanın tarayıcısı gibi ön istek (CORS preflight) gönderdik: `http://localhost:8000` ve `http://127.0.0.1:5500` izin aldı; `https://hasancomert.github.io`, `https://claude.ai` ve dosyadan açılan sayfa (`Origin: null`) 403 aldı. Yani site internete konsa bile dil modeli modu ancak ziyaretçinin kendi bilgisayarında, Ollama kuruluyken ve sayfa localhost'tan açılınca çalışır. `sunucu.py` bunun için var. Kural ve Trémaux modları her yerde çalışır.

Modeli doğrudan tarayıcıda (WebGPU ile) koşmak başka bir yol. WebLLM kütüphanesinin model listesinde `Qwen2.5-3B-Instruct-q4f16_1-MLC` var; gereken ekran belleği 2504,76 MB yazıyor [11]. Bunu denemedik. Ollama'daki `qwen2.5:3b` Q4_K_M nicemlemeli, WebLLM'deki q4f16_1; aynı istemle aynı kararları verip vermeyeceğini bilmiyoruz.

**Karar kodu Webots sürümüyle aynı.** `web/cekirdek.js`; `pilot.py`, `guvenlik.py`, `tremaux.py` ve `karar.py`'deki istem kodunun JavaScript karşılığı. `tests/test_web.py`, 150 labirentte (4×4, 5×5 ve 6×6; 25'er seed; iki döngü ayarı) beş farklı seçiciyle ve Trémaux modunda, toplam 900 koşuyu Python'da ve JavaScript'te adım adım karşılaştırır. Her adımda hücre, modele sorulup sorulmadığı, seçenekler, kararın kaynağı, açıklama ve Ollama'ya gidecek isteğin tamamı (sistem mesajı, kullanıcı mesajı, JSON şeması) aynı çıkmalı. Karşılaştırma `pilot.py`'nin bütün dallarından geçer. Denemek için JavaScript'teki döngü korumasından 6 hamlelik tekrarı çıkardık; test 290 koşuda farkla düştü.

Webots sürümünden farklar:

- **Hedef ızgaradaki bir hücre.** Webots'ta çıkış dış duvardaki bir açıklık. Sitede drone bitişi ancak yanındaki hücreden, aradaki taraf açıksa görür. İstemde çıkıştan söz eden yerler bitişe göre yazılır (ÇIKIŞ etiketi yerine BİTİŞ, "o taraf bitiş hücresi", "tek BİTİŞ hücresini arıyorsun"); istemin geri kalanı aynı.
- **Fizik ve sensör yok.** Drone hücrenin dört tarafını doğrudan labirent verisinden okur; bir hamle bir hücre.
- Bütçe 2·n², 6×6'da 72 hamle. Model cevabı için süre sınırı sitede 10 sn, değiştirilebilir.

**Ölçüm: 10 rastgele 6×6 labirent** (`web/arac/olc.mjs`, tohum 1–10; geliştirme ortamı, CPU; `qwen2.5:3b`, `temperature` 0, `seed` 0, süre sınırı 30 sn). 213 model kararının en yavaşı 5,5 sn sürdü (medyan 3,1 sn), yani sitedeki 10 sn sınırıyla da sonuç aynı olurdu.

| Tohum | En kısa yol | Kural | Trémaux | Dil modeli | Modelin kararı / otomatik hamle |
| --- | --- | --- | --- | --- | --- |
| 1 | 19 | 31 | 37 | 29 | 27 / 2 |
| 2 | 18 | 44 | 50 | 62 | 31 / 31 |
| 3 | 15 | 31 | 33 | 23 | 17 / 6 |
| 4 | 19 | 21 | 21 | 21 | 8 / 13 |
| 5 | 11 | 11 | 11 | 55 | 34 / 21 |
| 6 | 14 | 14 | 14 | 16 | 12 / 4 |
| 7 | 12 | 12 | 12 | 12 | 11 / 1 |
| 8 | 14 | 30 | 32 | 58 | 29 / 29 |
| 9 | 21 | 33 | 35 | 31 | 26 / 5 |
| 10 | 15 | 21 | 21 | 29 | 18 / 11 |
| **Ortalama** | 15,8 | **24,8** | 26,6 | 33,6 | |

- **6×6'da model hem kuraldan hem Trémaux'dan kötü:** ortalama 33,6 hamle; kural 24,8, Trémaux 26,6. Model 10 labirentin 3'ünde kuraldan iyi (tohum 1, 3, 9), 5'inde kötü, 2'sinde eşit. Hepsinde bitişe vardı; yedek ve güvenlik katmanı hiç devreye girmedi, 213 cevabın hepsi geçerliydi.
- **Farkın çoğu üç labirentten (tohum 2, 5, 8).** Üçünde de ilk farklı kararda iki yön de YENİ'ydi. Kural, eşit uzaklıkta sıradaki ilk yönü alır (KUZEY, DOĞU, GÜNEY, BATI); model öbürünü seçti. Modelin seçtiği kolda bitiş yoktu ve drone labirentin büyük bir kısmını gezip döndü; tohum 5'te en kısa yol 11 iken 55 hamle sürdü. Bu kararlarda kuralın seçimi de şans: iki YENİ yönden hangisinin bitişe gittiğini ikisi de bilmiyor. Modelin 213 kararının 198'inde hedef YENİ bir yerdi.
- 10 labirent az; ortalamalar birkaç kötü koşuya çok bağlı. Webots sürümünün 30 labirentlik ölçümüyle (son sürümde model 22,3, basit kural 22,4) doğrudan karşılaştırılamaz: boyut, labirent üreticisi ve hedef farklı.
- Site ile ölçüm aracı aynı kodu çalıştırıyor: tohum 10'da (sitenin varsayılan labirenti) iki yerde de 29 hamle.

Dosyalar: `sonuclar/web_6x6_qwen2.5-3b.csv` (koşular) ve `sonuclar/web_6x6_qwen2.5-3b_kararlar.jsonl` (her hamle).


## Son sürüm: tamamen gezilmiş kollar sorulmuyor

Yol takibi sürümüyle laptopta demo dünyası 17 hamle sürdü (46,2 sn; 12 kararı model verdi, 4 hamle otomatikti, 1 hamleyi güvenlik katmanı verdi). Aynı sürüm burada 15 hamle sürmüştü. Ekran görüntüsündeki sayaçlardan ve zemindeki çizgilerden hamle dizisini geri çıkardık: `KKBGGBKKGKGGGDGDG`. Buradaki dizi `KKBGGBKKGGGDGDG`; fark tek bir karar. Laptoptaki diziyi kodla yeniden oynattık:

| Hamle | Hücre | Ne oldu |
| --- | --- | --- |
| 7–8 | (0,2) → (0,3) → (0,4) | Model kuzeydeki hiç gidilmemiş hücrelere gitti. (0,4) köşe hücre, batısı dış duvar; çıkış orada olabilirdi. Bu keşif yerindeydi. |
| 9 | (0,4) → (0,3) | (0,4) çıkmaz çıktı, drone sormadan döndü. |
| 10 | (0,3) → (0,4) | Seçenekler KUZEY (GEREKSİZ: bilinen çıkmaz) ve GÜNEY (GEZİLDİ). Model KUZEY'i seçti. Burada aynı istemle GÜNEY'i seçmişti. |
| 11 | (0,4) → (0,3) | Çıkmazdan yine sormadan dönüş. |
| 12 | (0,3) → (0,2) | K, G, K, G tekrarını döngü koruması yakaladı; drone'u güneye güvenlik katmanı gönderdi. |

`temperature` 0 olsa da GPU'daki sayısal farklar bu cevabı değiştirdi. İstemde KUZEY için "GEREKSİZ: o taraf tamamen gezildi" yazıyordu; model yine seçti. Aynı sürüm 2B ölçümlerinde de 30 labirentin 3'ünde (seed 4, 22, 25) GEREKSİZ bir yönü bir kez seçmişti. Güvenlik katmanı da yalnız bu üç labirentte devreye girmişti, üçünde de GEREKSİZ seçimden iki hamle sonra (iki hücre arası gidip gelme).

Bu sürümde değişen: **tamamen gezilmiş kola açılan yön modele sunulmuyor** (`guvenlik.gereksiz_mi`, `pilot.py`).

- Tamamen gezilmiş kol: o yönden, bulunulan hücreye dönmeden, ne keşfedilmemiş bir yere ne de bilinen bir çıkışa varılamıyor. O taraftaki bütün hücreler gezildi ve hiçbirinde dışarı açılan bir taraf ölçülmedi, yani çıkış orada olamaz. İstemdeki GEREKSİZ etiketi tam bu durum.
- Böyle bir yön duvar gibi elenir. Ekranda seçeneklerin sonunda "KUZEY tamamen gezildi, sorulmadı" yazar.
- Elendikten sonra tek yön kalırsa drone sormadan oraya gider ("Otomatik"; durum satırında "öbür yollar tamamen gezildi"). Laptoptaki 10. hamle artık böyle: (0,3)'te KUZEY elenir, drone sormadan güneye gider.
- Bu, Trémaux'nun elemesinden farklı. Trémaux işaret sayısına bakarak gidilmiş geçitleri de eler ve hiç gidilmemiş olanı öne koyar. Burada yalnız çıkışın olamayacağı yönler elenir. YENİ ile GEZİLDİ, iki YENİ ya da iki GEZİLDİ arasındaki seçim modelde kalır.
- İstem değişmedi. `Pilot(..., gereksizi_ele=False)` eski davranışı verir; istem deneyi aracı kayıtlı koşuları böyle tekrar oynatır.

| 2B değerlendirme | Ort. hamle, seed 1–10 | Ort. hamle, seed 11–30 | GEREKSİZ seçimi (30 labirent) | Güvenlik katmanı hamlesi (30 labirent) | Modelin kararı, seed 1–10 |
| --- | --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 23,0 | 25,4 | – | – | – |
| Basit kural, LLM yok | 22,0 | 22,7 | – | – | – |
| `llm`, yol takibi sürümü | 20,2 | 24,6 | 3 | 3 | 169 |
| `llm`, son sürüm | **20,2** | **23,4** | 0 (sunulmuyor) | 0 | 119 |

- **30 labirentin hepsinde bütçe dolmadan çıktı; ortalama 22,3 hamle.** Trémaux 24,6, basit kural 22,4, yol takibi sürümü 23,2.
- **Ortalamanın düşmesinin çoğu şans.** 30 labirentin 21'inde hamle dizisi harfi harfine aynı kaldı. Elemenin doğrudan etkisi: seed 4, 22 ve 25'te GEREKSİZ seçim ortadan kalktı, üçünde de yol 2 hamle kısaldı. Öteki değişikliklerde model eşit etiketli iki seçenek arasında başka birini seçti. Bunların çoğunda istem değişmişti, çünkü listeden bir GEREKSİZ seçenek çıkmıştı; seed 19'da istem aynıydı ([ayrıntı](#son-sürüm-2b-ve-webots)). İyi gelenler: seed 6 (31'den 29'a), 17 (25'ten 13'e), 28 (35'ten 13'e). Kötü gelenler: seed 5 (31'den 35'e), 19 (23'ten 25'e), 30 (14'ten 24'e) ve yedek dünya (16'dan 18'e).
- **Modele daha az soruluyor.** Seed 1–10'da modelin kararı 169'dan 119'a indi, otomatik hamle 32'den 83'e çıktı. Düşüş çoğunlukla koridorlardan: 53 "tek yön kaldı" hamlesinin 48'i iki açık taraflı bir hücredeydi. Geride tamamen gezilmiş bir kol kalan koridorda ilerlemek artık sorulmuyor. Düşen sorularda seçeneklerden biri kesin olarak işe yaramazdı.
- **Modelin kalan zayıflığı geri dönüşte.** İki GEZİLDİ yön arasında uzak olanı seçebiliyor: geri dönüş kararlarının seed 1–10'da 7'sinin 1'inde, seed 11–30'da 14'ünün 5'inde. Uzaklık istemde yazıyor ama model karşılaştırmıyor. Bunu bu sürüm çözmüyor.
- **Webots'ta demo dünyası yine 15 hamle**, yedek dünya 18 (yol takibi sürümüyle 16). Hamle dizileri 2B ile aynı; döngü ve bütçe koruması hiç devreye girmedi. Demo dünyasının iki koşusundan birinde bir karar 10 sn sınırını aştı ve o yönü güvenlik katmanı seçti (yedek); yol değişmedi. Demo dünyasında laptoptaki 10. hamlenin yerinde artık otomatik bir hamle var.
- **Laptopta (RTX 4060) demo dünyası 41 sn'de çözüldü.** Ekran görüntüsü alınmadı; hamle sayısını ve kararların dağılımını bilmiyoruz. Yol takibi sürümünün laptoptaki 17 hamlesi 46,2 sn sürmüştü, hamle başına yaklaşık 2,7 sn. Bu hızla 41 sn yaklaşık 15 hamle eder, yani buradaki 15 hamlelik diziyle uyumlu. Bu bir tahmin, ölçüm değil.

Ayrıntılar: [Son sürüm: 2B ve Webots](#son-sürüm-2b-ve-webots).

## Önceki sürüm: otomatik çıkış, yol takibi ve sınırlı hedef

Etiketli istemle laptopta demo dünyası 23 hamle sürdü (en kısa yol 11). Ekran görüntüsündeki sayaçlardan ve zemindeki çizgilerden hamle dizisini geri çıkardık. Bunlarla uyumlu iki dizi var; ikisinde de aynı hatalar görülüyor:

- (2,0) hücresinde çıkış seçenekler arasındaydı; model onu seçmedi, batıya döndü.
- Model iki kez bilinen bir çıkmaza yeniden girdi: (0,4) ve (0,0). İstemde ikisi de GEREKSİZ yazıyordu.

Aynı sürümün 2B değerlendirmesindeki 246 kararı türlerine ayırdık:

| Durum | Modelin seçimi |
| --- | --- |
| Hiç gidilmemiş (YENİ) bir yön var | 179 kararın hepsinde YENİ |
| ÇIKIŞ var | 11 kararın 9'unda ÇIKIŞ |
| YENİ ve ÇIKIŞ yok, geri dönmek gerekiyor | 56 kararın 34'ünde en yakın GEZİLDİ, 10'unda daha uzak bir GEZİLDİ, 12'sinde GEREKSİZ |

GEREKSİZ yönü seçtiği 12 kararın hepsinde model `hedef`e "YENİ" yazmıştı, oysa hücrede YENİ bir yön yoktu. Yani hata, geri dönüşte ve model hücrede olmayan bir etiketi hedeflediğinde çıkıyordu.

Bu sürümde değişenler:

1. **Çıkış görününce drone sormadan çıkar.** `klasik` ve `llm-kisitli` modları bunu zaten yapıyordu.
2. **Yol takibi.** Model GEZİLDİ bir yönü seçerse drone o yoldan en yakın keşfedilmemiş yere kadar sormadan gider (`guvenlik.yon_rotasi`); orada model yeniden sorulur. Hangi yoldan gidileceğini model seçer, kod yalnız o yolu sürdürür.
3. **`hedef` yalnız hücredeki etiketlerden biri olabilir.** JSON şemasındaki `hedef` listesi her kararda o hücrenin seçeneklerinde geçen etiketlerle sınırlanıyor (`karar.hucre_etiketleri`). Yön seçenekleri aynı; GEREKSİZ yön hâlâ seçilebilir.
4. **`temperature` 0** (önceden 0,2), makineler arası farkı azaltmak için.

Üçüncü değişikliği önce kayıtlı durumlarda denedik (`tools/istem_deneyi.py --geri-donus`). Etiketli istemin 2B kayıtlarından geri dönülmesi gereken 46 durum (YENİ, ÇIKIŞ ve bilinen çıkış yok) modele aynı istemle yeniden soruldu:

| `hedef` şeması | Doğru tür (en yakın GEZİLDİ) | GEREKSİZ seçti |
| --- | --- | --- |
| Dört etiketten biri (önceki sürüm) | 21/46 | 10 |
| Yalnız hücredeki etiketler (bu sürümden beri) | 36/46 | 1 |

Kalan 10 hatanın 9'unda model daha uzak bir GEZİLDİ yönü seçti: GEZİLDİ yönlerin uzaklığını karşılaştırmıyor. Üç örnekli (few-shot) bir istem de denendi; sınırlı şemadan iyi değildi ve eklenmedi. Bu deneme geçici bir betikle yapıldı, araçta yok.

| 2B değerlendirme, 10 labirent (seed 1–10) | Çıkış | 50 hamle dolmadan çıktı | Ort. hamle | En kısa yolun katı | Güvenlik katmanı hamlesi (toplam) |
| --- | --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 10/10 | 10/10 | 23,0 | 1,71 | – |
| Basit kural, LLM yok (aşağıda) | 10/10 | 10/10 | 22,0 | 1,66 | – |
| `llm`, eski istem | 10/10 | 0/10 | 64,6 | 5,00 | 226 |
| `llm`, etiketli istem | 10/10 | 9/10 | 29,2 | 2,15 | 20 |
| `llm`, yol takibi | 10/10 | 10/10 | 20,2 | 1,47 | 1 |

Seed 11–30'da (20 labirent daha) sıralama değişti: basit kural 22,7, model 24,6, Trémaux 25,4 hamle ([ayrıntılar](#yol-takibi-sürümü-2b-ve-webots)).

Webots'ta bu sürümle demo dünyası 15 hamle sürdü (en kısa yol 11; etiketli istemle 17, eski istemle 55), yedek dünya 16 hamle (en kısa yol 12; 22 ve 44). İki dünyada da hamle dizisi 2B'dekiyle harfi harfine aynı ve güvenlik katmanı hiç devreye girmedi. Ayrıntılar: [Yol takibi sürümü: 2B ve Webots](#yol-takibi-sürümü-2b-ve-webots).

**Bu sayılar nasıl okunmalı:**

- Çıkışa çıkma ve yol takibi kod. Modelin kararı artık esasen keşif sırası: birden çok YENİ yön varken hangisine gidileceği ve geri dönerken hangi GEZİLDİ yoldan gidileceği. 10 labirentteki 202 hamlenin 169'u modelin kararı, 32'si otomatik, 1'i güvenlik katmanının.
- "Basit kural", bu sürümle aynı otomatik hamleleri yapan ve modelin yerine "önce YENİ (sıra K, D, G, B), yoksa en yakın GEZİLDİ" diyen koddur. YENİ yönleri rastgele sırayla seçen aynı kural bu 10 labirentte ortalama 23,5 hamle yaptı; 500 denemenin %4'ünde ortalaması 20,2 ya da daha azdı. Yani modelin sırası bu labirentlerde rastgele seçimden iyi görünüyor, ama 10 labirent küçük bir örnek.
- **20 labirentte daha (seed 11–30) model ortalama 24,6 hamle yaptı:** Trémaux'dan az (25,4) ama basit kuraldan çok (22,7; YENİ sırası rastgele seçilince 21,8). 30 labirentin toplamında model 23,2, Trémaux 24,6, basit kural 22,4 hamle. Yani model Trémaux'dan biraz iyi, basit kuraldan biraz kötü; seed 1–10'daki üstünlük genele yayılmadı. 30 labirentin hepsinde bütçe dolmadan çıktı.
- Bu sürüm laptopta 17 hamle sürdü (burada 15): model (0,3)'te bilinen bir çıkmaza yeniden girdi. Açıklama ve düzeltme: [Son sürüm](#son-sürüm-tamamen-gezilmiş-kollar-sorulmuyor).

## Daha önceki sürüm: etiketli istem ve yeni görünüm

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

Bu sürümde model ortalamada hâlâ Trémaux'dan kötüydü (29,2'ye 23,0 hamle). 10 labirentin 5'inde Trémaux kadar ya da ondan az hamle yaptı. Zayıf noktası, birden çok GEZİLDİ yön varken hamle sayılarını karşılaştırmamasıydı: seed 3'te üç hücre arasında gidip geldi ve bütçe doldu. Zekânın bir kısmı etiketleri hesaplayan kodda; bunu [Varsayımlar](#varsayımlar-ve-dürüstlük-notları) bölümünde açıkça yazdık. Ayrıntılar: [Etiketli istem](#etiketli-istem-2b-10-labirent).

Görünüm de değişti. Uzun gölgeler kalktı: ana ışık neredeyse tepeden geliyor ve gölge kameradan uzağa düşüyor. Labirentin tabanı ve hücre çizgileri eklendi, duvarların üstüne açık renk başlık kondu. Drone'un etrafına turuncu bir halka eklendi. Halka, taban ve çizgiler yalnız görsel: fizik ve sensörler onları görmez.

## Geri bildirimden sonra yapılanlar

| Geri bildirim | Ne yapıldı | Kanıt |
| --- | --- | --- |
| Gerçek LLM ile tek bir koşu yok. | Ollama ve `qwen2.5:3b` ile hem 2B değerlendirmede (10 labirent) hem Webots'ta koşuldu. `qwen2.5:7b` ile kısa bir karşılaştırma yapıldı. Her kararın istemi, modelin ham cevabı ve süresi kayıtlı. | [Sonuçlar](#sonuçlar-gerçek-model), `sonuclar/` |
| Trémaux yönleri eliyor, LLM yalnız eşit kalanlar arasından seçiyor; çıkış LLM'siz de garanti. | `llm` modunda her hücrede bütün açık yönler soruluyor. Trémaux yalnız hafıza tutuyor: ziyaret ve geçiş sayıları. Çıkış garantisini artık yalnız güvenlik katmanı veriyor. Eski davranış karşılaştırma için `llm-kisitli` adıyla duruyor. | `pilot.py`, `guvenlik.py` |
| Demo labirentinde 15 hamlenin 12'si otomatik, LLM'e yalnız 3 kavşak kalıyor. | Yol ayrımlarında model soruluyor. Sormadan yapılan hamleler: çıkmaz sokaktan dönüş, öbür yönler tamamen gezilmişse kalan tek yöne gitme, çıkış görününce dışarı çıkış ve modelin seçtiği bilinen yolu sürdürme ([Son sürüm](#son-sürüm-tamamen-gezilmiş-kollar-sorulmuyor)). Son sürümle Webots demo koşusunda 15 hamlenin 11'inde model soruldu; 4'ü otomatikti (2 çıkmazdan dönüş, 1 tek yön, 1 çıkış). 2B değerlendirmede 10 labirentteki 202 hamlenin 119'u (%59) modelin kararıydı; yol takibi sürümünde 169'u (%84). Düşüş, tamamen gezilmiş kolların artık sorulmamasından: düşen sorularda seçeneklerden biri kesin olarak işe yaramazdı. | [Webots](#webots-demo-dünyaları-gerçek-model) |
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
| Turuncu "GÜVENLİK KATMANI · iki hücre arasında gidip geliyor" ya da "aynı 4 (6) hamlelik döngüyü tekrarlıyor" | Drone aynı kapalı yolu üst üste iki kez gitti. Bir hamleyi güvenlik katmanı verdi, sonraki karar yine modelin. Son sürümle 2B değerlendirmede 30 labirentin hiçbirinde olmadı. Yol takibi sürümüyle 3 kez olmuştu, üçü de model GEREKSİZ bir yöne girdikten sonra; etiketli istemle ilk 10 labirentte 10 kez ([Sonuçlar](#sonuçlar-gerçek-model)). |
| Drone aynı birkaç hücre arasında uzun süre dolaşıyor | Model, döngü korumasının yakalamadığı bir yol izliyor (ör. üç hücre arasında, her seferinde biraz farklı). 50 hamle dolunca güvenlik katmanı çıkışa götürür. Etiketli istemle 10 labirentin 1'inde oldu (seed 3); son sürümle 30 labirentin hiçbirinde bütçe dolmadı. |
| "Bu Python'da numpy yok" | `C:\webots-ws\venv\Scripts\python.exe -m pip install numpy` |
| Webots açılırken "Giriş Noktası Bulunamadı … libssl-3-x64.dll" penceresi | Başka bir programın (ör. MySQL Shell) OpenSSL DLL'i PATH'te. Webots kendi `libssl-3-x64.dll`'ini getirmediği için onu yüklemeye çalışıyor. `demo.ps1` bu klasörleri yalnız kendi açtığı Webots için PATH'ten çıkarır. Pencere yine çıkarsa "Tamam" de; laptoptaki denemede Webots bundan sonra normal çalıştı. |
| "Webots bulunamadı" | Betik Webots'u iki varsayılan kurulum klasöründe (`C:\Program Files\Webots`, `%LOCALAPPDATA%\Programs\Webots`), kurulum programının kayıt defterine yazdığı klasörde ve PATH'te arar. `webotsw.exe`, kurulum klasörünün altında `msys64\mingw64\bin` içindedir [8]. Bulunamazsa yolu ver, ör. `-Webots "C:\Webots\msys64\mingw64\bin\webotsw.exe"`. |
| Drone kalkmıyor, Webots konsolunda Python hatası var | Webots > Tools > Preferences > Python command, venv'deki `python.exe` olmalı (Proje 1'deki ayar). |

## Ekranda ne var

**Sol üst:**

- Mod ve model, ör. "Kararları LLM veriyor · model: qwen2.5:3b".
- O anki durum: hücre, "LLM düşünüyor… 2,4 sn", hareket. Drone modelin seçtiği bilinen yolu sürerken hareket satırının sonunda "seçilen yere gidiyor", öbür yönler tamamen gezildiği için sormadan gidiyorsa "öbür yollar tamamen gezildi" yazar. Otomatik hamlede karar satırı değişmez, son model kararını göstermeye devam eder.
- Son karar ve süresi. Renk kararın kaynağını gösterir: mavi LLM (`sahte` modda "Sahte LLM"), turuncu YEDEK ya da GÜVENLİK KATMANI, koyu gri Trémaux.
- Kararın altında seçilen yönün istemdeki etiketi ve bilgisi yazar, ör. "Gördüğü: YENİ · hiç gidilmedi" ya da "Gördüğü: GEZİLDİ · 1 kez gidildi · yeni yere 2 hamle". `-Gerekce` açıksa modelin kendi gerekçesi tırnak içinde yazar.
- Seçenekler, yani modele sorulan yönler. Tamamen gezilmiş bir kol elendiyse satırın sonunda yazar, ör. "Seçenekler: DOĞU, GÜNEY · KUZEY tamamen gezildi, sorulmadı".

**Sağ üst:**

- süre (çıkışta durur),
- karar sayaçları: LLM, Yedek, Otomatik (çıkmazdan dönüş, öbür yönler tamamen gezilince kalan tek yöne gitme, çıkışa çıkma, yol takibi; `sahte` modda LLM yerine Sahte; `klasik` modda Trémaux ve Otomatik),
- hamle sayısı ve gezilen hücre sayısı,
- güvenlik katmanı hamle verdiyse turuncu "Güvenlik katmanı N".

**Zemin:**

- Açık renk taban ve ince çizgiler labirentin hücreleridir. Sarı disk başlangıç, yeşil kapı ve zemin çıkıştır.
- Drone'un etrafındaki turuncu halka, küçük drone'u uzaktan seçmek içindir. Zemindeki gri disk drone'un altındaki noktadır. İkisi de yalnız görseldir, sensörler görmez.
- Geçilen koridorlar boyanır: bir kez geçilen mavi, iki kez geçilen kırmızı.

**Sonda:** büyük yeşil "ÇIKIŞ BULUNDU" yazısı ve özet satırı (süre, hamle, LLM, yedek ve güvenlik kararları).

## Nasıl çalışıyor

Durum makinesi: KALKIŞ → ALGILA → (model sorulacaksa) DÜŞÜN → HAREKET → ALGILA … → çıkış → İNİŞ.

### Modlar

| Mod | Kim karar veriyor | Model ne zaman sorulur, seçenekler ne |
| --- | --- | --- |
| `llm` (varsayılan) | LLM; güvenlik katmanı yalnız hata, döngü ve bütçe için | En az iki yönün ötesinde keşfedilecek yer ya da bilinen çıkış olan her hücrede; seçenekler bu yönler, geldiği yön dahil. Tamamen gezilmiş kollar sorulmaz. Sormadan yapılanlar: çıkmazdan dönüş, öbür yönler tamamen gezilmişse kalan tek yöne gitme, çıkış görününce dışarı çıkış, model GEZİLDİ bir yön seçtiyse o yoldan en yakın keşfedilmemiş yere kadar gitme. |
| `llm-kisitli` | LLM, Trémaux'nun izin verdiği yönler arasından | Yalnız Trémaux birden fazla yöne izin verdiğinde. Geri bildirimdeki eski davranış; karşılaştırma için duruyor. |
| `klasik` | Trémaux | Hiç sorulmaz. Birden fazla izinli yön varsa sıradaki ilki seçilir (kuzey, doğu, güney, batı). |
| `sahte` | Elle yazılmış bir kural. **LLM değildir.** | `llm` ile aynı akış. Yalnız Ollama'sız test içindir. |

`sahte` modun kuralı seçenekleri şu sırayla karşılaştırır: çıkış; komşuya en az gidilmiş olan (hiç gidilmemiş önce); en az geçilen geçit; geldiği yön olmayan; uzun koridor; dış duvara yakın taraf; sonra sabit tohumlu rastgele seçim. Ekranın üstünde "Sahte LLM (test modu, gerçek model değil)" yazar.

Webots'tan bağımsız karar kodu `pilot.py` içinde. Controller ve 2B değerlendirme aracı aynı kodu kullanır.

### Güvenlik katmanı

`guvenlik.py`, bilinen geçitler üzerinde genişlik öncelikli arama yapar. Önce bilinen bir çıkış kapısını, yoksa en yakın keşfedilmemiş kapıyı arar. Sonra drone'un oraya giden ilk adımını döndürür. Bu katman yalnız beş durumda devreye girer:

| Durum | Ekranda |
| --- | --- |
| Model süre sınırında (varsayılan 10 sn) cevap vermedi ya da cevap geçersiz | turuncu "YEDEK (güvenlik katmanı)" |
| Son hamleler aynı kapalı yolu üst üste iki kez tekrarlıyor: 2 hamle (K, G, K, G), 4 hamle (bir kareyi iki kez dönmek) ya da 6 hamle | turuncu "GÜVENLİK KATMANI" |
| Hamle sayısı bütçeyi (2·n²) doldurdu; çıkışa kadar model sorulmaz | turuncu "GÜVENLİK KATMANI" |
| Duvar yönleri | Modele hiç sunulmaz. |
| Tamamen gezilmiş kol (istemde GEREKSİZ) | Modele sunulmaz; seçenekler satırında "… tamamen gezildi, sorulmadı" yazar. Tek yön kalırsa drone sormadan oraya gider (Otomatik). |

Kapalı yol, başladığı hücreye dönen yoldur (kuzey sayısı güneye, doğu sayısı batıya eşit). Aynı diziyi tekrarlasa da kapalı olmayan yol (D, K, D, K merdiveni) yeni hücrelere gittiği için döngü sayılmaz.

Aynı dosyadaki `yon_bilgisi`, istemdeki etiketleri bulur: bir yönden, bulunulan hücreye geri dönmeden, keşfedilmemiş bir yere ve bilinen bir çıkışa en az kaç hamle olduğu. Bu bilgi isteme yazılır.

`gereksiz_mi` aynı aramayla tamamen gezilmiş kolu bulur. Bir yönden, bulunulan hücreye dönmeden, ne keşfedilmemiş bir yere ne de bilinen bir çıkışa varılamıyorsa o taraftaki bütün hücreler gezilmiştir ve hiçbirinin ölçülen bir tarafı dışarı açılmıyordur. Çıkış orada olamaz; bu yön duvar gibi elenir (`yararli_yonler`). Bütün yönler böyle çıkarsa hiçbiri elenmez; tutarlı bir haritada bu olmaz. Bu, ölçümlerin doğru olduğunu varsayar: bir duvar yanlış ölçülürse yanlış bir yön elenebilir. Bütün Webots koşularında hamle dizisi 2B ile aynı çıktı, yani ölçümler labirentle uyuştu.

`yon_rotasi` yol takibinin yolunu bulur. Model GEZİLDİ bir yönü seçince, o yönden ve bulunulan hücreye dönmeden en yakın keşfedilmemiş yere giden en kısa yolu döndürür. Drone bu yolu sormadan gider; yolun sonunda model yeniden sorulur. Sensör yol üzerinde beklenmeyen bir duvar ölçerse yol bırakılır ve model sorulur.

### LLM'e giden istem

İstem amacı, drone'un bildiklerini ve etiketlerin anlamını anlatır. İstem yön elemez; hangi yönlerin sorulacağını pilot belirler: duvarlar ve tamamen gezilmiş kollar listede yoktur. Sistem mesajında GEREKSİZ etiketinin tanımı duruyor, çünkü önceki sürümlerde bu seçenekler de soruluyordu ve istem deneyleri bu metinle yapıldı. Son sürümde GEREKSİZ bir seçenek ancak bütün yönler tamamen gezilmiş görünürse sorulur; tutarlı bir haritada bu olmaz. Bir ipucu cümlesi var: "Çıkış yalnız keşfedilmemiş yerlerde olabilir; GEREKSİZ bir yola girmek hamle kaybettirir." Bu bir algoritma kuralı değil ama modele hangi etiketin kötü olduğunu söylüyor.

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

Modelin cevabı `{"hedef": "YENİ", "yon": "BATI"}` oldu (etiketli istemle 2,5 sn; yol takibi sürümünde 3,1 sn; son sürümde aynı cevap, 2,5 sn). Eski istemle aynı hücrede cevap `{"yon": "GUNEY"}` olmuştu: batı hiç gidilmemişken geldiği yöne dönmüştü. Eski istemin tam metni git geçmişinde (`controllers/labirent_drone/karar.py`, commit `71720ba`).

Bulunulan hücrede dışarı açılan bir taraf varsa o seçenek "ÇIKIŞ: bu taraf labirentin dışına açılıyor" diye yazar.

- **Cevap:** `{"hedef": "...", "yon": "..."}`. Ollama'nın `format` alanı bir JSON şeması alır [2]. `hedef` yalnız o hücrenin seçeneklerinde geçen etiketlerden biri, `yon` yalnız sorulan yönlerden biri olabilir; cevap ayrıca denetlenir. Drone'un gideceği yönü `yon` belirler. `hedef`, modele önce ne aradığını yazdırmak için var. Etiketli istemin ilk sürümünde `hedef` dört etiketten biri olabiliyordu; model hücrede olmayan "YENİ"yi yazıp GEREKSİZ bir yöne gidebiliyordu ([Önceki sürüm](#önceki-sürüm-otomatik-çıkış-yol-takibi-ve-sınırlı-hedef)).
- **Gerekçe:** `-Gerekce` (ya da `LABIRENT_GEREKCE=1`) ile şema `{"hedef": "...", "yon": "...", "gerekce": "..."}` olur. Gerekçe 100 karakterle sınırlıdır, böylece JSON yarıda kesilmez. Varsayılanda gerekçe istenmez; nedeni [Gözlemler](#gözlemler) bölümünde.
- **Tekrar üretilebilirlik:** `temperature` 0 ve `seed` 0 (yol takibi sürümünden önce `temperature` 0,2). Aynı istemde aynı cevap beklenir; GPU'lu bir makinede sayısal farklar yine de bazı cevapları değiştirebilir. Laptopta bunu gördük: yol takibi sürümüyle demo dünyasının (0,3) hücresinde model burada GÜNEY'i, laptopta KUZEY'i seçti ([Son sürüm](#son-sürüm-tamamen-gezilmiş-kollar-sorulmuyor)). Etiketli istemde ölçüm olmadığı için Webots'ta da aynı durumda aynı istem gider; demo ve yedek dünyada Webots'taki hamle dizisi 2B ile aynı çıktı. Eski istemde koridor uzunluğu sensörden geldiği için yollar ayrılabiliyordu ([Gözlemler](#gözlemler)).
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

**Ölçüm ortamı:** geliştirme ortamı (Linux, 4 CPU çekirdeği, GPU yok), Ollama 0.40.24, `qwen2.5:3b` (3,1 milyar parametre, Q4_K_M nicemleme; `ollama show` çıktısı). Ayarlar: `temperature` 0,2 (yol takibi sürümünden beri 0), `seed` 0, süre sınırı 10 sn. Eski istemde cevap yalnız yöndü; etiketli istemde önce hedef etiketi, sonra yön. Son sürümün seed 1–10 ölçümü bir kapsayıcıda yapıldı; seed 11–30 ve Webots ölçümleri o kapsayıcı yeniden başladıktan sonra. Yeniden başlama seed 11–30 koşusunu 17. labirentten sonra kesti ve koşu baştan tekrarlandı. Seed 11–17'nin 112 kararı iki koşuda harfi harfine aynı yolu verdi ama ikincisinde daha yavaştı (medyan 2,47 yerine 3,47 sn). Nedenini bilmiyoruz.

**Laptopta hız testi** (Windows, RTX 4060, `tools/llm_hiz_testi.py`, 5 karar): modelin ilk yüklenmesi 9,7 sn, karar medyanı 0,20 sn, en kötü 0,50 sn; 5 cevabın 5'i geçerli. Bu, yukarıdaki CPU ölçümünden (medyan 3,0 sn) yaklaşık 15 kat hızlı; model büyük olasılıkla GPU'da çalıştı. Laptopta Webots'ta demo dünyasında eski istemle bir `llm` koşusu yapıldı: 23 hamlede çıktı (59,5 sn), 18 kararı model, 4 hamleyi güvenlik katmanı verdi, 1 hamle otomatikti; kararlar ekranda 0,2 sn görünüyordu. Aynı dünyada buradaki CPU koşusu 55 hamle sürmüştü; model aynı ama cevaplar farklı. Etiketli istemle laptopta demo dünyası 23 hamle sürdü (60,7 sn; 16 kararı model, 2 hamleyi güvenlik katmanı verdi, 5 hamle otomatikti); aynı sürüm burada 17 hamle sürmüştü. Yol takibi sürümüyle laptopta 17 hamle sürdü (46,2 sn; 12 kararı model, 1 hamleyi güvenlik katmanı verdi, 4 hamle otomatikti); burada 15 hamle sürmüştü ([Son sürüm](#son-sürüm-tamamen-gezilmiş-kollar-sorulmuyor)). Son sürümle laptopta demo dünyası 41 sn'de çözüldü; ekran görüntüsü alınmadığı için hamle sayısını bilmiyoruz. 2B değerlendirmeler ve site laptopta denenmedi.

### Son sürüm: 2B ve Webots

Aynı 30 labirent ve iki demo dünyası; `temperature` 0, `seed` 0. Seed 1–10 ve demo dünyalarında süre sınırı 10 sn. Seed 11–30'da, yol takibi sürümünün koşusuyla aynı olsun diye 30 sn; 295 kararın en yavaşı 7,4 sn sürdü, yani 10 sn sınırıyla da sonuç aynı olurdu. `klasik`, basit kural ve yol takibi sütunları aşağıdaki ölçümlerden. Basit kural tamamen gezilmiş bir yönü hiç seçmediği için onun sonucu bu sürümle değişmez.

| Seed | En kısa yol | `klasik` | Basit kural | `llm`, yol takibi | `llm`, son sürüm | Ne değişti (ilk farklı karar) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 19 | 19 | 19 | 21 | 21 | aynı dizi |
| 2 | 8 | 16 | 16 | 16 | 16 | aynı dizi |
| 3 | 10 | 34 | 38 | 18 | 18 | aynı dizi |
| 4 | 11 | 23 | 21 | 23 | 21 | (3,4)'teki GEREKSİZ seçim artık yok |
| 5 | 17 | 37 | 33 | 31 | 35 | (0,3)'te eşit uzaklıktaki iki GEZİLDİ'den öbürü |
| 6 | 19 | 33 | 29 | 31 | 29 | (3,1)'de iki YENİ'den öbürü |
| 7 | 13 | 17 | 15 | 13 | 13 | aynı dizi |
| 8 | 10 | 10 | 10 | 10 | 10 | aynı dizi |
| 9 | 18 | 18 | 18 | 18 | 18 | aynı dizi |
| 10 | 17 | 23 | 21 | 21 | 21 | aynı dizi |
| **Ortalama (1–10)** | 14,2 | 23,0 | 22,0 | 20,2 | **20,2** | |
| demo (121) | 11 | 15 | 15 | 15 | 15 | aynı dizi |
| yedek (123) | 12 | 18 | 16 | 16 | 18 | (0,3)'te iki GEZİLDİ'den uzak olanı (4 hamle; öbürü 2) |

Yolun ayrıldığı dört labirentte de ilk farklı karar, yol takibi sürümünde GEREKSİZ bir seçeneğin de sorulduğu bir hücrede. Seed 4'te model o seçeneği seçmişti; öbürlerinde liste kısalınca model eşit etiketli seçenekler arasında başka birini seçti.

| `llm` kararları, seed 1–10 | Yol takibi | Son sürüm |
| --- | --- | --- |
| Hamle: LLM + otomatik + güvenlik katmanı | 169 + 32 + 1 | 119 + 83 + 0 |
| Otomatik hamleler | 13 çıkmazdan dönüş, 10 çıkış, 9 yol takibi | 13 çıkmazdan dönüş, 53 tek yön kaldı, 10 çıkış, 7 yol takibi |
| Geldiği yön seçenekteyken geri döndü | 4/166 (%2) | 3/100 (%3) |
| Listedeki ilk yönü seçti (rastgele seçimde beklenen) | %49 (%45) | %58 (%45) |
| Birden çok YENİ varken listedeki ilk YENİ'yi seçti (rastgele seçimde beklenen) | 38/43 (%49) | 39/43 (%49) |
| Başka seçenek varken GEREKSİZ yönü seçti | 1/169 | 0 (sorulmuyor) |
| `hedef` ile seçilen yönün etiketi farklı | 1/169 | 0/119 |
| Güvenlik katmanı: döngü + bütçe (hamle) | 1 + 0 | 0 + 0 |
| Karar süresi, medyan (en kötü) | 2,93 sn (5,13) | 2,69 sn (5,04) |
| İstem / cevap, medyan token | 453 / 18 | 453 / 18 |

- İki demo dünyası dahil 142 LLM cevabının hepsi geçerliydi ve süre sınırında geldi.
- 53 "tek yön kaldı" hamlesinin 48'i iki açık taraflı bir hücredeydi, yani koridordaydı. 45'inde drone hiç gidilmemiş bir hücreye ilerledi; geride tamamen gezilmiş bir kol kalmıştı. Yol takibi sürümünde bu sorular da soruluyordu ve model bu tür bir soruda GEREKSİZ yönü 10 labirentte bir kez seçmişti (seed 4).
- İlk seçeneği seçme oranı soruların bileşimine bağlı, sürümler arasında doğrudan karşılaştırılamaz. Sıra eğilimi en açık, etiketleri eşit seçeneklerde görülüyor: birden çok YENİ varken model 43 kararın 39'unda listedeki ilk YENİ'yi seçti.
- `sahte` mod da aynı otomatik hamleleri ve elemeyi kullanıyor. Ortalaması 25,0'dan 23,2 hamleye indi. Seed 3'te kural GEREKSİZ bir yönü seçmişti; o yön artık sorulmuyor (38'den 36'ya). Seed 2 (30'dan 16'ya), 6 (23'ten 21'e) ve yedek dünyada (16'dan 12'ye) kural GEREKSİZ seçmemişti. Oradaki fark eşitlik bozmada kullanılan rastgele sayılardan: kural her soruda her seçenek için bir sayı çekiyor, daha az soru sorulunca sonraki eşitlikler başka sayılarla bozuluyor.

**Seed 11–30 (20 labirent daha).**

| Seed 11–30, 20 labirent | Çıkış | 50 hamle dolmadan çıktı | Ort. hamle | En kısa yolun katı |
| --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 20/20 | 20/20 | 25,4 | 1,93 |
| Basit kural, YENİ sırası K, D, G, B | 20/20 | 20/20 | 22,7 | 1,71 |
| `llm`, yol takibi | 20/20 | 20/20 | 24,6 | 1,83 |
| `llm`, son sürüm | 20/20 | 20/20 | 23,4 | 1,74 |

- Yol takibi sürümüne göre 14 labirentte hamle dizisi harfi harfine aynı, 4'ünde kısa, 2'sinde uzun. Seed 22 ve 25'te model GEREKSİZ bir yönü seçmişti; o yön artık sorulmuyor ve ikisinde de yol 2 hamle kısaldı (27'den 25'e, 39'dan 37'ye). Seed 17, 28 ve 30'da ilk farklı karar, GEREKSİZ bir seçeneğin listeden çıktığı hücrede: model iki YENİ'den öbürünü seçti. Sonuç seed 17'de 25'ten 13'e, 28'de 35'ten 13'e indi, 30'da 14'ten 24'e çıktı.
- Seed 19'da (0,4) hücresinde istem iki sürümde harfi harfine aynıydı: iki GEZİLDİ yön, doğuda keşfedilmemiş yere 6, güneyde 5 hamle. Yol takibi sürümü güneyi, son sürüm doğuyu seçti; yol 23 yerine 25 hamle sürdü. Ayarlar aynıydı (`temperature` 0, `seed` 0). Nedenini ölçmedik. Bir tahmin: Ollama, önceki istekle ortak başlangıcı önbellekten (KV cache) kullanıyor; istemin ne kadarının yeniden hesaplandığı önceki isteğe bağlı ve bu, kayan noktalı sonucu çok az değiştirebilir.
- Model 20 labirentin 9'unda Trémaux'dan az, 5'inde çok hamle yaptı (6'sında eşit). Basit kuraldan 2'sinde az, 8'inde çok hamle yaptı (10'unda eşit).
- 295 kararın türleri: YENİ bir yön varken 281 kararın hepsinde YENİ seçildi. Geri dönüşte 14 kararın 9'unda en yakın GEZİLDİ, 5'inde daha uzak bir GEZİLDİ seçildi. Birden çok YENİ varken 82 kararın 72'sinde listedeki ilk YENİ seçildi. Güvenlik katmanı hiç devreye girmedi; otomatik hamleler 28 çıkmazdan dönüş, 82 tek yön kaldı, 20 çıkış, 42 yol takibi.
- Karar süresi medyanı 3,20 sn, en kötüsü 7,38 sn.

Dosyalar: `sonuclar/2b_qwen2.5-3b_eleme.csv` ve `sonuclar/2b_qwen2.5-3b_eleme_kararlar.jsonl` (seed 1–10, 121, 123; `llm` ve `sahte`); `sonuclar/2b_qwen2.5-3b_eleme_11-30.csv` ve `sonuclar/2b_qwen2.5-3b_eleme_11-30_kararlar.jsonl` (seed 11–30; `llm`). Webots: `sonuclar/webots_qwen2.5-3b_eleme/`.

### Yol takibi sürümü: 2B ve Webots

Aynı 10 labirent ve iki demo dünyası; `temperature` 0, `seed` 0, süre sınırı 10 sn. `klasik` ve etiketli istem sütunları önceki ölçümlerden. "Basit kural" sütunu LLM'siz koddan: yol takibi sürümüyle aynı otomatik hamleler, modelin yerine "önce YENİ (sıra K, D, G, B), yoksa en yakın GEZİLDİ".

| Seed | En kısa yol | `klasik` | Basit kural | `llm`, etiketli istem | `llm`, yol takibi |
| --- | --- | --- | --- | --- | --- |
| 1 | 19 | 19 | 19 | 27 | 21 |
| 2 | 8 | 16 | 16 | 16 | 16 |
| 3 | 10 | 34 | 38 | 60 | 18 |
| 4 | 11 | 23 | 21 | 21 | 23 |
| 5 | 17 | 37 | 33 | 45 | 31 |
| 6 | 19 | 33 | 29 | 39 | 31 |
| 7 | 13 | 17 | 15 | 15 | 13 |
| 8 | 10 | 10 | 10 | 10 | 10 |
| 9 | 18 | 18 | 18 | 36 | 18 |
| 10 | 17 | 23 | 21 | 23 | 21 |
| **Ortalama (1–10)** | 14,2 | 23,0 | 22,0 | 29,2 | **20,2** |
| demo (121) | 11 | 15 | 15 | 17 | 15 |
| yedek (123) | 12 | 18 | 16 | 22 | 16 |

| `llm` kararları, seed 1–10 | Etiketli istem | Yol takibi |
| --- | --- | --- |
| Hamle: LLM + otomatik + güvenlik katmanı | 246 + 26 + 20 | 169 + 32 + 1 |
| Otomatik hamleler | 26 çıkmazdan dönüş | 13 çıkmazdan dönüş, 10 çıkış, 9 yol takibi |
| Geldiği yön seçenekteyken geri döndü | 23/243 (%9) | 4/166 (%2) |
| Listedeki ilk yönü seçti (rastgele seçimde beklenen) | %46 (%44) | %49 (%45) |
| Başka seçenek varken GEREKSİZ yönü seçti | 12/246 | 1/169 |
| `hedef` ile seçilen yönün etiketi farklı | 59/246 | 1/169 |
| Güvenlik katmanı: döngü + bütçe (hamle) | 10 + 10 | 1 + 0 |
| Karar süresi, medyan (en kötü) | 2,39 sn (5,46) | 2,93 sn (5,13) |
| İstem / cevap, medyan token | 459 / 18 | 453 / 18 |

- İki demo labirenti dahil 194 LLM cevabının hepsi geçerliydi ve süre sınırında geldi.
- Seed 3'te etiketli istemle bütçe dolmuştu (60 hamle); yol takibi sürümüyle 18 hamle. Seed 4'te yol takibi sürümü etiketli istemden 2 hamle uzun sürdü.
- Karar süresinin medyanı 2,39'dan 2,93 sn'ye çıktı. Nedenini incelemedik; istem ve cevap uzunluğu aynı.
- `sahte` mod da aynı otomatik hamleleri kullanıyor. Ortalaması 25,8'den 25,0 hamleye indi; yalnız seed 1 değişti (41'den 33'e).

**Seed 11–30 (20 labirent daha).** Bu koşuda süre sınırı 30 sn'ydi, çünkü aynı anda aynı Ollama'yla başka bir deney koşuyordu. 389 LLM kararının 1'i 10 sn'yi aştı (seed 12, 11,9 sn); varsayılan sınırla o hamleyi güvenlik katmanı seçerdi.

| Seed 11–30, 20 labirent | Çıkış | 50 hamle dolmadan çıktı | Ort. hamle | En kısa yolun katı |
| --- | --- | --- | --- | --- |
| `klasik` (yalnız Trémaux) | 20/20 | 20/20 | 25,4 | 1,93 |
| Basit kural, YENİ sırası K, D, G, B | 20/20 | 20/20 | 22,7 | 1,71 |
| Basit kural, YENİ sırası rastgele (labirent başına 20 deneme) | 20/20 | 20/20 | 21,8 | 1,64 |
| `llm`, yol takibi | 20/20 | 20/20 | 24,6 | 1,83 |

- Model 20 labirentin 9'unda Trémaux'dan az, 6'sında çok hamle yaptı. Basit kuraldan 3'ünde az, 11'inde çok hamle yaptı.
- 389 kararın türleri: YENİ bir yön varken 367 kararın hepsinde YENİ seçildi. Geri dönüşte 22 kararın 16'sında en yakın GEZİLDİ, 4'ünde daha uzak bir GEZİLDİ, 2'sinde GEREKSİZ seçildi. Güvenlik katmanı 2 kez devreye girdi (iki hücre arası gidip gelme).
- Fark çoğunlukla hangi YENİ yöne önce gidildiğinden geliyor. Ör. seed 28'de Trémaux en kısa yoldan çıktı (13 hamle), model önce öbür tarafı gezdi (35). Seed 24'te tersi oldu: Trémaux 40, model 16.

Dosyalar: `sonuclar/2b_qwen2.5-3b_yol_takibi.csv` ve `sonuclar/2b_qwen2.5-3b_yol_takibi_kararlar.jsonl` (seed 1–10, 121, 123; `llm` ve `sahte`); `sonuclar/2b_qwen2.5-3b_yol_takibi_11-30.csv` ve `sonuclar/2b_qwen2.5-3b_yol_takibi_11-30_kararlar.jsonl` (seed 11–30; `klasik` ve `llm`). Webots: `sonuclar/webots_qwen2.5-3b_yol_takibi/`.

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
3. Etiket "GEREKSİZ" oldu: 29,2 hamle. Etiketler son sürümde de bu.

Kayıtlı durumlarda, aynı araçla (`temperature` 0, `seed` 0):

| Biçim ve kötü yönün etiketi | Eski istemin kayıtları, seed 1–2 (30 durum) | ÇIKMAZ koşusunun kayıtları, seed 3, 5, 6, 9 (40 durum) |
| --- | --- | --- |
| Yalnız yön, GEREKSİZ | 26 doğru, 4 kez GEREKSİZ | 27 doğru, 10 kez GEREKSİZ |
| Önce hedef, BOŞ | 24 doğru, 5 kez BOŞ | 29 doğru, 10 kez BOŞ |
| Önce hedef, ÇIKMAZ | 28 doğru, 2 kez ÇIKMAZ | 27 doğru, 11 kez ÇIKMAZ |
| Önce hedef, GEREKSİZ (etiketli istem) | 23 doğru, 7 kez GEREKSİZ | 32 doğru, 6 kez GEREKSİZ |

Bu deneyler küçük ve sonuçları karışık. Etiketler belirgin fark yarattı. "Önce hedef" biçiminin katkısı belirsiz: ilk 30 durumda yalnız yön daha iyi, zor 40 durumda önce hedef daha iyi. Tam 10 labirentlik koşu yalnız "önce hedef" biçimiyle yapıldı. Araç çıktısı: `sonuclar/istem_gelistirme/istem_deneyi.txt`.

Bu tablo aracın düzeltilmeden önceki hâliyle üretildi. Araç istemin kendi kopyasını kullanıyordu. O kopyada GEZİLDİ tanımında "ya da bilinen çıkış" yoktu (bütün durumlarda), bilinen çıkışa giden yol da "o yoldan None hamlede" diye yazılıyordu. İkinci sütundaki 40 durumun 4'ünde bilinen bir çıkış vardı; ilk sütunda yoktu. Araç artık istemi `karar.py`'den alıyor ve bunu `tests/test_istem_deneyi.py` denetliyor. [Yol takibi sürümü](#önceki-sürüm-otomatik-çıkış-yol-takibi-ve-sınırlı-hedef) bölümündeki deney düzeltilmiş araçla yapıldı.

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
| demo (seed 121) | `llm`, son sürüm | çıktı | 15 (11) | 10 (+1 yedek) | 0 + 0 | 4 | 40,2 sn | 3,79 sn (3,34–6,75) |
| demo (seed 121) | `llm`, yol takibi | çıktı | 15 (11) | 12 | 0 + 0 | 3 | 47,3 sn | 3,46 sn (2,95–6,62) |
| demo (seed 121) | `llm`, etiketli istem | çıktı | 17 (11) | 13 | 1 + 0 | 3 | 46,9 sn | 3,22 sn (2,92–6,13) |
| demo (seed 121) | `llm`, eski istem | çıktı | 55 (11) | 45 | 3 + 5 | 2 | 125,9 sn | 3,86 sn (3,10–6,95) |
| demo (seed 121) | `llm-kisitli` | çıktı | 11 (11) | 3 | 0 | 8 | 28,8 sn | 3,40 sn (3,27–3,46) |
| demo (seed 121) | `klasik` | çıktı | 15 (11) | – (Trémaux 3) | – | 12 | 37,6 sn | – |
| yedek (seed 123) | `llm`, son sürüm | çıktı | 18 (12) | 12 | 0 + 0 | 6 | 44,2 sn | 3,50 sn (3,12–4,21) |
| yedek (seed 123) | `llm`, yol takibi | çıktı | 16 (12) | 13 | 0 + 0 | 3 | 39,8 sn | 3,53 sn (3,27–4,30) |
| yedek (seed 123) | `llm`, etiketli istem | çıktı | 22 (12) | 18 | 2 + 0 | 2 | 53,1 sn | 3,41 sn (2,63–3,87) |
| yedek (seed 123) | `llm`, eski istem | çıktı | 44 (12) | 31 | 7 + 0 | 6 | 101,6 sn | 3,56 sn (2,59–4,67) |
| yedek (seed 123) | `llm-kisitli` | çıktı | 12 (12) | 3 | 0 | 9 | 31,0 sn | 2,99 sn (2,65–3,18) |
| yedek (seed 123) | `klasik` | çıktı | 18 (12) | – (Trémaux 4) | – | 14 | 44,2 sn | – |

- **Son sürümle iki dünyada da hamle dizisi 2B değerlendirmedekiyle harfi harfine aynı** (demo: `KKBGGBKKGGGDGDG`, yedek: `KDKBBGGBKKGDGBGGDG`). Döngü ve bütçe koruması hiç devreye girmedi. Demo dünyasında (0,3) hücresindeki hamle artık otomatik: kuzey tamamen gezildiği için sorulmadı. Laptopta model tam bu hücrede bilinen çıkmaza yeniden girmişti.
- Demo dünyasında (1,3) hücresindeki karar 10 sn sınırını aştı. O hamleyi güvenlik katmanı seçti (yedek) ve 2B'deki modelle aynı yönü, hiç gidilmemiş güneyi seçti; yol değişmedi. Nedenini incelemedik. Aynı koşuyu ekran görüntüsü için bir kez daha yaptık: yine 15 hamle ve aynı dizi; 11 kararın hepsi sınırın içinde geldi (medyan 4,20 sn), uçuş 37,6 sn.
- Yedek dünyada son sürüm 18 hamle sürdü, yol takibi sürümü 16. (0,3)'te model iki GEZİLDİ yönden uzak olanı seçti (keşfedilmemiş yere 4 hamle, öbürü 2).
- **Yol takibi sürümüyle de iki dünyada güvenlik katmanı hiç devreye girmedi.** Hamle dizileri 2B değerlendirmedekiyle harfi harfine aynı (demo: `KKBGGBKKGGGDGDG`, yedek: `KDKBBGGBKKGGGGDG`). Otomatik hamleler her dünyada iki çıkmazdan dönüş ve bir çıkıştı; yol takibi bu iki dünyada hiç gerekmedi. Demo dünyasında etiketli istemden farkı tek bir karar: (0,3) hücresinde model artık GEREKSİZ kuzeye (bilinen çıkmaz) değil güneye gitti.
- **Etiketli istemle iki dünyada da model bütçe dolmadan çıktı.** Hamle dizileri 2B değerlendirmedekiyle harfi harfine aynı (demo: `KKBGGBKKGKGGGDGDG`). Güvenlik katmanının hamleleri iki hücre arası gidip gelmeden geldi.
- Eski istemle 82, etiketli istemle 31, yol takibi sürümüyle 25 LLM kararının hepsi 10 sn içinde geçerli geldi. Son sürümle 23 kararın 22'si; biri sınırı aştı (yukarıda).
- **Eski istemle demo dünyasında model 50 hamlede çıkışa varamadı.** Bütçenin son 25 hamlesinde üç hücrelik bir koridorda gidip geldi (G, G, K, K tekrarı). O zamanki gidip gelme koruması yalnız iki hücre arasındaki gidip gelmeyi (K, G, K, G) yakalıyordu, bu dört hamlelik tekrarı yakalamadı (koruma sonra genişletildi). Bütçe dolunca çıkışa güvenlik katmanı götürdü.
- Eski istemle yedek dünyada model 44 hamlede çıktı. 7 hamleyi gidip gelme koruması verdi. Son hamlede çıkış seçenekler arasındaydı ve model onu seçti.
- `llm-kisitli` iki dünyada da en kısa yoldan çıktı. Modelin üç kararı da Trémaux'nun eşit bıraktığı yönler arasındaydı.
- Canlı demoda drone düşünürken havada bekler, yani izleyicinin gördüğü süre uçuş ile düşünmenin toplamıdır. Bu makinedeki karar süreleriyle demo dünyasındaki `llm` koşusu son sürümle yaklaşık 1,5 dakika sürer: 40,2 sn uçuş ve 52,1 sn düşünme (yol takibi sürümüyle 47,3 ve 44,5 sn; etiketli istemle 46,9 ve 44,7 sn; eski istemle 125,9 ve 178,2 sn). Düşünme süresine sınırı aşan 10 sn'lik karar da dahil. Uçuştaki fark hamlelerden değil: hamleler iki koşuda da 33,5 sn sürdü, fark ilk algılamaya kadar geçen sürede (5,8 sn'ye 13,0 sn). Laptopta etiketli istemle kararlar ekranda 0,3 sn görünüyordu ve 23 hamlelik koşu 60,7 sn sürdü.

Dosyalar: `sonuclar/webots_qwen2.5-3b_eleme/` (son sürüm; `ikinci_kosu/` ekran görüntüsü için yapılan tekrar), `sonuclar/webots_qwen2.5-3b_yol_takibi/` (yol takibi), `sonuclar/webots_qwen2.5-3b_etiketli/` (etiketli istem) ve `sonuclar/webots_qwen2.5-3b/` (eski istem); özet CSV ve her koşunun bütün kararlarını içeren JSON.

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

- **Eski istemle model çoğu zaman geldiği yere dönüyordu.** `llm` modunda geldiği yön seçenekler arasındayken model 379 kararın 225'inde (%59) geri döndü. Hiç gidilmemiş bir komşu varken 190 kararın 109'unda daha önce gidilmiş bir komşuyu seçti. İki bilgi de istemde yazıyordu ("geldiğin yön", "hiç gidilmedi"). Gidip gelme koruması bu yüzden eklendi. Etiketli istemle geri dönme oranı %9, yol takibi sürümüyle %2 (166 kararın 4'ü), son sürümle %3 (100 kararın 3'ü).
- **Listedeki ilk seçeneğe eğilim.** Model 382 kararın 239'unda (%63) listedeki ilk seçeneği seçti. Seçim rastgele olsaydı beklenen oran %45'ti (her kararda 1/seçenek sayısı, kararlar üzerinden ortalama). Seçenekler hep kuzey, doğu, güney, batı sırasıyla yazılıyor. Etiketli istemle oran %46 (beklenen %44), yol takibi sürümüyle %49 (%45), son sürümle %58 (%45). Bu oranlar soruların bileşimine bağlı olduğu için sürümler arasında doğrudan karşılaştırılamaz. Eğilim en açık, etiketleri eşit seçeneklerde görülüyor: birden çok YENİ yön varken model listedeki ilk YENİ'yi son sürümle 43 kararın 39'unda, yol takibi sürümüyle 38'inde seçti (rastgele seçimde beklenen %49). Sırayı karıştırmayı denemedik.
- **`llm-kisitli` neredeyse `klasik` kadar iyi, çünkü işi Trémaux yapıyor.** Trémaux yönleri elediği için modelin seçimi sonucu az etkiliyor: 24,8 hamle, Trémaux'da 23,0. Model 10 labirentte yalnız 51 kez soruldu. Geri bildirimdeki tespit ("çıkış LLM'siz de garanti") ölçümde de görülüyor.
- **Cevaplar hep geçerli.** Ollama'nın JSON şeması desteği [2] sayesinde eski istemle 433, etiketli istemle 2B'de 246, yol takibi sürümüyle 2B'de 194 (seed 11–30'da 389), son sürümle 2B'de 142 (seed 11–30'da 295) cevabın hepsi sorulan yönlerden biriydi.
- **Gerekçe istemek kararı yavaşlatıyor, gerekçeler de işe yaramıyordu.** İlk sürümde model yönün yanında 12 kelimelik bir gerekçe de yazıyordu. Aynı 10 durumda gerekçelerin 2'si talimatı aynen kopyaladı ("en fazla 12 kelimelik Türkçe tek cümle"), 2'si seçilen yönle çelişti. Yalnız yön istemek medyan karar süresini 4,75 sn'den 2,5 sn'ye indirdi. Bütün cevaplar `sonuclar/gerekce_denemesi.md` dosyasında.
- **Webots ile aynı CPU.** GPU'suz makinede Webots ve Ollama aynı çekirdekleri paylaşınca kararlar süre sınırına takıldı. Ayrıntı: [CPU paylaşımı](#cpu-paylaşımı-webots-ve-ollama).
- **Döngü koruması 4 ve 6 hamlelik tekrarlara genişletildi.** Eski istemle 2B koşularda 10 labirentin 8'inde, ilk 50 hamle içinde aynı dört ya da altı hamlelik kapalı dizinin üst üste tekrar edildiği görülmüştü (ör. G, G, K, K, G, G, K, K). Koruma artık 2, 4 ve 6 hamlelik kapalı tekrarları yakalıyor. Etiketli istemle 10 labirentte 10 kez, yol takibi sürümüyle 30 labirentte 3 kez devreye girdi, son sürümle hiç. Yakalamadığı dolaşmalar var: seed 3'te üç hücre arasında, her seferinde biraz farklı gidip geldi.
- **Eski istemle aynı labirentte 2B ve Webots farklı yollar.** 3B model demo dünyasından 2B değerlendirmede 39, Webots'ta 55 hamlede çıktı; yedek dünyada bu sayılar 56 ve 44. Model iki ortamda ilk kez farklı cevap verdiğinde (demo dünyasında 3., yedek dünyada 23. soruda) iki istem arasındaki tek fark geldiği yönün koridoruydu: 2B'de "0.9 m", Webots'ta "0.8 m". Webots koşularının istemlerinde geldiği yönün koridoru 324 satırın 187'sinde 2B'dekinden kısa yazıldı, hiç uzun yazılmadı; öteki yönlerin 444 satırının hepsi 2B ile aynıydı. Muhtemel neden, drone'un hücre merkezinde değil 5 cm'lik varış toleransı içinde, geldiği tarafta durması. Yani istemdeki tek bir rakam modelin cevabını değiştirebiliyor. Ollama'nın iki ortamda farklı iş parçacığı sayısıyla (3 ve 4) çalışmasının da payı olabilir; bunu ayrıca ölçmedik. `klasik` modda kararlar koridor uzunluğuna bağlı olmadığı için iki ortamın yolları aynı ([Webots kabul koşusu](#webots-kabul-koşusu)). Etiketli istemde koridor uzunluğu yok; demo ve yedek dünyada 2B ile Webots'un yolu aynı çıktı.

## Varsayımlar ve dürüstlük notları

- **Drone neyi biliyor?** Labirentin dış boyutunu (5×5), hücre boyunu (0,6 m), GPS konumunu ve kendi yönünü. İç duvarları bilmez, sensörleriyle bulur. Gezdiği hücrelerin açık taraflarını hafızada tutar; istemdeki etiketler bu basit ızgara haritasından çıkar. SLAM ya da kamerayla görme yok.
- **LLM ne iddia ediyor?** Drone'u Trémaux'dan hızlı yapmak iddiasında değil. Kararları model veriyor ve sonucu ölçülüyor. Eski istemle 3B model Trémaux'dan belirgin biçimde kötüydü (64,6'ya 23,0 hamle), etiketli istemle de kötüydü (29,2). Son sürümle 30 labirentte Trémaux'dan az hamle yaptı (22,3'e 24,6) ve LLM'siz basit bir kuralla neredeyse aynı (22,4). Seed 1–10'da 20,2 hamleyle ikisinden de iyiydi; seed 11–30'da Trémaux'dan iyi, basit kuraldan kötüydü (23,4'e 22,7). Yol takibi sürümüne göre düşüşün çoğu şans ([Son sürüm](#son-sürüm-tamamen-gezilmiş-kollar-sorulmuyor)).
- **Zekânın bir kısmı kodda.** Etiketleri kod hesaplıyor: bilinen harita üzerinde genişlik öncelikli arama. Son sürümde kod ayrıca çıkış görününce drone'u dışarı çıkarıyor, model bilinen bir yolu seçince o yolu sonuna kadar sürüyor, `hedef` alanını hücredeki etiketlerle sınırlıyor ve tamamen gezilmiş kolları hiç sormuyor. "Önce YENİ, yoksa en yakın GEZİLDİ" diyen basit bir kural, aynı otomatik hamlelerle 30 labirentte ortalama 22,4 hamle yaptı, model 22,3. Modelin elinde kalan karar keşif sırası: hangi YENİ yöne gidileceği ve geri dönerken hangi GEZİLDİ yoldan gidileceği. Yalnız çıkışın olamayacağı yönler eleniyor: model GEREKSİZ bir yönü artık seçemiyor ama iki GEZİLDİ yönden uzak olanı seçebiliyor. YENİ'yi GEZİLDİ'ye tercih etmek koda yazılmadı; model onu istemdeki tanımlardan ve ipucu cümlesinden çıkarıyor.
- **Ölçüm ortamı laptop değil.** Gerçek model ölçümleri geliştirme ortamında yapıldı: Linux, 4 CPU çekirdeği, GPU yok. Laptopta (RTX 4060) hız testi (karar medyanı 0,20 sn) ve demo dünyasında üç `llm` koşusu yapıldı: eski istemle 23 hamle, etiketli istemle 23, yol takibi sürümüyle 17. Aynı dünya burada etiketli istemle 17, yol takibi sürümüyle 15 hamle sürmüştü; aynı `seed` ile, `temperature` 0 iken bile GPU'daki sayısal farklar bazı cevapları değiştirdi. Son sürümle laptopta demo dünyası 41 sn'de çözüldü; hamle sayısı kaydedilmedi. 2B değerlendirmeler ve site laptopta denenmedi.
- **`demo.ps1` laptopta denendi.** Geliştirme ortamında PowerShell yok, betik orada yalnız statik olarak denetlendi. Laptoptaki ilk çalıştırmada Webots'u bulamadı, çünkü Webots `C:\Webots` klasörüne kurulmuştu; kayıt defterinden arama bu yüzden eklendi. İkinci çalıştırmada Webots açılırken MySQL Shell'in OpenSSL DLL'i bir hata penceresi çıkardı, sonra demo eski istemle sonuna kadar gitti (23 hamle). Üçüncü çalıştırma (etiketli istem) iki düzeltmeden sonraydı: betik `-Webots` verilmeden Webots'u buldu ve demo sonuna kadar gitti. Bu çalıştırmada DLL penceresinin çıkıp çıkmadığını bilmiyoruz. Yol takibi sürümüyle (17 hamle) ve son sürümle (41 sn) yapılan laptop koşuları da sonuna kadar gitti.
- **Kamera açısı:** Kamera, zemin görüntünün tamamını kaplayacak şekilde ayarlı. Görüntüyü fareyle döndürürsen arka plan görünür ve yazılar okunması zor bir zemine düşebilir. Reload World kamerayı da geri getirir.

## Testler

`labirent_drone/` klasöründen:

```bash
python -m unittest discover -s tests
```

214 birim testi var. Webots ve Ollama gerekmez; Ollama istemcisi, testin açtığı küçük bir HTTP sunucusuyla denenir.

| Dosya | Ne denetleniyor |
| --- | --- |
| `test_pilot.py` | Her modda kimin karar verdiği; `llm` modunda açık yönlerin sorulması; tamamen gezilmiş kolların sorulmaması (tek yön kalınca otomatik, `gereksizi_ele=False` ile eski davranış, kötü bir modelle 30 labirentte hiç GEREKSİZ seçenek sorulmaması); çıkış görününce otomatik çıkış; yol takibi (GEZİLDİ seçilince yol, YENİ seçilince yol yok, ölçüm yolla çelişince yolun bırakılması, `yol_takibi=False` ile eski davranış); 2, 4 ve 6 hamlelik döngü koruması (kapalı olmayan tekrar döngü sayılmaz); bütçe dolunca güvenlik katmanı; her labirentten çıkış |
| `test_guvenlik.py` | Güvenlik katmanının bilinen çıkışa ya da en yakın keşfedilmemiş kapıya yönelmesi; istemdeki etiketlerin kaynağı (`yon_bilgisi`); tamamen gezilmiş kol (`gereksiz_mi`, 20 labirentte istemdeki GEREKSİZ etiketiyle aynı); yol takibinin yolu (`yon_rotasi`) |
| `test_tremaux.py` | İşaretler, üç Trémaux kuralı, dış duvardaki açıklıktan çıkış, serbest harekette duvar denetimi |
| `test_karar.py` | İstem ve etiketler, JSON şeması (önce hedef, sonra yön; `hedef` hücredeki etiketlerle sınırlı; `temperature` 0), cevap denetimi, süre sınırı, HTTP sınırı, `num_thread`, gerekçeli ve gerekçesiz biçim |
| `test_algi.py`, `test_ucus.py`, `test_ekran.py` | Sensörden açık yön, hız komutları, ekran metni (otomatik hamlede durum satırına eklenen neden dahil) ve zemin şeritleri (saf fonksiyonlar) |
| `test_labirent.py`, `test_dunya.py` | Seed'den labirent üretimi, en kısa yol, `.wbt` dünyasının içeriği (ışıklar, taban ve hücre çizgileri, duvar başlıkları, yalnız görsel drone halkası); demo dünyalarının üreticiyle güncel olması |
| `test_ayarlar.py`, `test_llm_hiz.py`, `test_degerlendir_2b.py` | Ortam değişkenleri; hız testi ve 2B değerlendirme araçları |
| `test_istem_deneyi.py` | İstem deneyi aracının modele controller'la aynı istemi göndermesi; geri dönüş durumlarının seçimi; "doğru tür" puanı |

| `test_web.py` | Sitenin karar kodunun Python'la aynı kararları vermesi (900 koşu, adım adım, Ollama'ya gidecek istek dahil); sitenin JavaScript testleri; `web/sunucu.py`'nin dosyaları doğru türle sunması |

Sitenin JavaScript testleri `web/` klasöründen `node --test test/*.test.mjs` ile de koşar (49 test): labirent düzenleme; rastgele labirentin 300 tohumda çözülebilir olması ve her hücreye ulaşılması; kural ve Trémaux'nun 200 rastgele labirentte bitişe varması; koşu adımları, süre sınırı ve duraklatma; Ollama istemcisi; ölçüm aracı. Node kurulu değilse `test_web.py`'deki siteyle ilgili testler atlanır.

Controller'ın kendisi (`labirent_drone.py`) birim testinde yok. Webots'ta `tools/toplu_kosu.py` ile koşularak denendi. Sitenin arayüzü (`uygulama.js`) de birim testinde yok; Chromium'da Playwright ile denendi: düzenleme, geri alma, klavye, kural, Trémaux ve dil modeli koşuları, localhost dışından açılma, dar ekran ve koyu tema.

## Dosyalar

```text
labirent_drone/
  demo.ps1                     laptopta tek komutla demo
  worlds/demo.wbt, yedek.wbt   demo dünyaları (seed 121 ve 123) ve yanlarındaki .wbproj ayarları
  controllers/labirent_drone/
    labirent_drone.py          Webots controller: durum makinesi, uçuş, ekran
    pilot.py                   karar akışı: dört mod, kim ne zaman karar verir, tamamen gezilmiş kolların elenmesi, yol takibi (Webots'tan bağımsız)
    guvenlik.py                güvenlik katmanı (en yakın keşfedilmemiş yön), istemdeki etiketler, tamamen gezilmiş kollar ve yol takibinin yolu, BFS ile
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
  web/                         tarayıcı sürümü: 6×6 labirent düzenleyici
    index.html, stil.css       sayfa
    uygulama.js                arayüz: tahta, düzenleme, koşu kontrolü, karar paneli, günlük
    cekirdek.js                karar kodu: pilot.py, guvenlik.py, tremaux.py ve istemin JavaScript karşılığı
    labirent.js                ızgara, duvarlar, en kısa yol, rastgele çözülebilir labirent
    kosu.js                    bir koşunun adımları: kim karar verir, süre sınırı, duraklatma
    ollama.js                  tarayıcıdan Ollama'ya istek
    sunucu.py                  siteyi 127.0.0.1:8000'de açar
    arac/olc.mjs               karar kodunu Node'da rastgele labirentlerde toplu koşar
    test/                      JavaScript testleri (node --test)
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

# yalnız geri dönülmesi gereken durumlarda: hedef dört etiketten biri mi, hücredekilerden biri mi
python tools/istem_deneyi.py sonuclar/2b_qwen2.5-3b_etiketli_kararlar.jsonl --seedler 1-10 \
    --durum 100 --bicimler hedef,hedef-s --geri-donus

# sitenin karar kodunu Node'da rastgele 6×6 labirentlerde koş (web/ klasöründen; dil modeli için Ollama açık olmalı)
(cd web && node arac/olc.mjs --tohumlar 1-10 --yontemler kural,tremaux,llm --model qwen2.5:3b --sure 30 \
    --cikti ../sonuclar/web_6x6_qwen2.5-3b.csv --kararlar ../sonuclar/web_6x6_qwen2.5-3b_kararlar.jsonl)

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
11. WebLLM, `src/config.ts` (hazır model listesi: `Qwen2.5-3B-Instruct-q4f16_1-MLC`, `vram_required_MB`): <https://raw.githubusercontent.com/mlc-ai/web-llm/main/src/config.ts>
