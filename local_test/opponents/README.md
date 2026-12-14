# Örnek rakipler

Cyberbotics'in yarışma için yayımladığı altı örnek controller. Her klasör, ilgili deponun
`controllers/participant/` klasörünün değiştirilmemiş kopyasıdır. Kaynak depo, commit ve tarih
`sources.json` dosyasındadır. Lisans: Apache-2.0 (her deponun `LICENSE` dosyası).

| Ad | Ne yapıyor (koddan) |
|---|---|
| alice | `HandWave.motion` dosyasını döngüde oynatır; yerinden kıpırdamaz (pasif rakip). |
| bob | Omuzları 1.3 rad'a kaldırır; `getTime() == 1` olduğunda `Forwards50` oynatır. Kayan nokta eşitliği yüzünden bu koşul hiç tutmayabilir. |
| charlie | `Stand` sonrası `ForwardLoop` ile yürür ve kendi `Shove.motion` dosyasını oynatır; düşünce kalkmaz. |
| david | `ForwardLoop` ile yürür; düşünce kalkar. |
| eve | Kamerayla rakibi arar, döner, yana adım atar; düşünce kalkar. |
| fatima | `GaitManager` ile yan yan yürür, rakibe doğru kavis çizer; düşünce kalkar. |

Yerel koşuda bütün controller'lar aynı `controllers/utils` ve `controllers/motions` klasörlerini
kullanır (şablondaki dosyalar). Resmi koşuda her controller kendi deposunun klasörlerini kullanıyordu.
Fark yalnızca alice'te var: onun deposunda `utils` yok ve `HandWave.motion` ilk pozunda bir eklem
1.5 yerine 1.49797 rad. Bu farkı ihmal ediyoruz.
