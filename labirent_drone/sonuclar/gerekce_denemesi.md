# Gerekçe denemesi: modelden gerekçe istemeli mi?

Tarih: 2026-12-18.

**Ortam:** geliştirme ortamı (Linux, 4 CPU çekirdeği, GPU yok), Ollama 0.40.24, `qwen2.5:3b`.

**Durumlar:** demo labirentinden (seed 121) alınan aynı 10 hücre durumu. Bunlar `tools/llm_hiz_testi.py` içindeki `ornek_durumlar(adet=10)` ile üretildi. İstem `karar.py`'deki istemin aynısı. Yalnız sistem mesajının son cümlesi (cevap biçimi) ve Ollama'ya giden JSON şeması değiştirildi.

**Not:** Deneme repoda olmayan kısa bir betikle yapıldı. Aşağıdaki cevaplar betiğin çıktısından aynen alındı.

## Özet

| Cevap biçimi | Medyan süre | Geçerli JSON | Gerekçeler |
| --- | --- | --- | --- |
| A. Önce gerekçe: `{"gerekce": "en fazla 12 kelimelik Türkçe tek cümle", "yon": "seçeneklerden biri"}` (ilk sürüm) | 4,75 sn | 10/10 | 2'si talimatı aynen kopyaladı. 2'si seçilen yönle çelişti. Çoğu anlamsız. |
| B. Önce gerekçe, düzyazıyla tarif: "kendi kısa Türkçe cümlenle yaz" | — | en az 1 geçersiz | Gerekçeler uzadı (64 token). Bir cevap geçerli JSON değildi; muhtemelen 80 token'lık üretim sınırında kesildi. Deneme orada durdu. |
| C. Önce yön, gerekçe en çok 90 karakter (JSON şemasında `maxLength`) | 6,05 sn | 10/10 | Daha cümleye benziyor. Biri Çince yazıldı. Biri seçilen yönle karıştı. Bazıları 90. karakterde kesildi. |
| D. Önce yön, gerekçe en çok 60 karakter ve "Yalnız Türkçe yaz." | 5,95 sn | 10/10 | Çoğu kelimenin ortasında kesildi ("ilerleyebilg", "çıkışa ula"). |
| E. Yalnız yön: `{"yon": "..."}` | 2,5 sn | 10/10 | Gerekçe yok. |

**Karar:** Varsayılan biçim E oldu. A–D'deki gerekçeler ekranda drone'un neden o yöne gittiğini anlatmıyordu ve kararı yaklaşık 2–2,4 kat yavaşlatıyordu. Gerekçe isteğe bağlı kaldı: `LABIRENT_GEREKCE=1` ya da `demo.ps1 -Gerekce`. Bu ayar C'ye benzer bir biçim kullanır: önce yön, gerekçe en çok 100 karakter, sonda "Yalnız Türkçe yaz." notu. Bu son biçim ayrıca denenmedi.

Ollama'nın verdiği sayaçlara göre süredeki fark üretimden geliyor. A'da cevap başına 29–54 token üretildi, E'de 9–10 token.

## Cevaplar

### A (ilk sürüm)

| Hücre | Seçenekler | Seçim | Süre | Gerekçe |
| --- | --- | --- | --- | --- |
| (2,3) | K, D, G | G | 4,6 sn | en az 1 hamle daha fazla gidebilirsin |
| (2,4) | G, B | G | 4,0 sn | en fazla 12 kelimelik Türkçe tek cümle |
| (1,4) | D, G | G | 5,0 sn | en az 12 hamleyle çıkışa ulaşmak için KÜÇÜK BATı seçildi |
| (1,3) | K, G | G | 4,0 sn | en fazla 12 kelimelik Türkçe tek cümle |
| (1,2) | K, B | K | 6,5 sn | güney yönü seçildi çünkü bu yönde en az bir hücre daha ilerleyebilir ve labirentin sonuna doğru ilerleyebilir |
| (0,2) | K, D, G | K | 5,1 sn | en az 12 hamleyle çıkışa ulaşmak için KUZEY yönünü seç |
| (0,3) | K, G | K | 4,8 sn | en az 12 hamleyle çıkışa ulaşmak için KUZEY yönünü seçiyorum |
| (0,3) | K, G | K | 4,7 sn | en az 12 hamleyle çıkışa ulaşmak için KUZEY yönünü seç |
| (0,2) | K, D, G | K | 4,5 sn | en az 3 hamleyle çıkışa ulaşılabilir |
| (0,1) | K, D | K | 5,1 sn | en az 12 hamleyle çıkışa ulaşmak için KUZEY yönünü seçtiğim |

### C (önce yön, en çok 90 karakter)

| Hücre | Seçenekler | Seçim | Süre | Gerekçe |
| --- | --- | --- | --- | --- |
| (2,3) | K, D, G | K | 6,5 sn | Günümüzdeki koridorunuzun açık kalmasını ve 3 hücre daha ilerleyip çıkışa ulaşabilmek için |
| (2,4) | G, B | G | 5,5 sn | Dış duvarın 4 hücre kadar uzak olduğu ve daha az hamleyle çıkışa ulaşabilmem için, daha az |
| (1,4) | D, G | G | 5,1 sn | Dış duvardaki ÇIKIŞI arıyorsun ve güney yönü bu yönde geçer. |
| (1,3) | K, G | G | 5,4 sn | Dış duvarın 3 hücre kadar uzak olduğu için daha ileri gidebilirsiniz. |
| (1,2) | K, B | B | 6,0 sn | Dış duvarın yakınında olan ve daha az açılım gösteren güney yönü seçerken, batı yönü daha |
| (0,2) | K, D, G | G | 6,6 sn | Güney yönü seçerken, en az 4 hücre daha ilerleyebilir ve daha az hamleyle çıkışa ulaşabili |
| (0,3) | K, G | G | 6,4 sn | Güney yönü seçerken, en az 2 kez geçilmiş olan ve en az 3 hücreye kadar dışa çıkabilecek y |
| (0,3) | K, G | G | 5,5 sn | Dış duvarın 3 hücre kadar olan yol, daha az hamleyle çıkışa ulaşmak için en uygun seçenek. |
| (0,2) | K, D, G | K | 6,2 sn | Ku朕择了是北方向，尽管已经尝试了几次南方向，但北方向的走廊长度较短，且离出口更近。 |
| (0,1) | K, D | K | 6,1 sn | Küçük açılıkla ilerleyerek daha az hamleyle çıkışa ulaşmak için geri adım atmak istiyorum. |

### E (yalnız yön)

| Hücre | Seçenekler | Seçim | Süre |
| --- | --- | --- | --- |
| (2,3) | K, D, G | K | 3,0 sn |
| (2,4) | G, B | G | 2,4 sn |
| (1,4) | D, G | G | 2,4 sn |
| (1,3) | K, G | G | 2,6 sn |
| (1,2) | K, B | K | 2,5 sn |
| (0,2) | K, D, G | G | 2,7 sn |
| (0,3) | K, G | K | 2,4 sn |
| (0,3) | K, G | K | 2,4 sn |
| (0,2) | K, D, G | K | 2,9 sn |
| (0,1) | K, D | K | 2,5 sn |

Aynı durumda biçimler arasında seçimin değiştiğine dikkat: ör. (1,2)'de A ve E KUZEY'i, C BATI'yı seçti. Cevap biçimi kararın kendisini de etkiliyor.
