# Varlık kataloğu ve ekipman çalışma alanı

Katalog, **yapılandırılmış sentetik üniteleri**, **yüklenen saha verisinin
ekipmanlarını** ve **yalnızca geçmişte gözlenen kimlikleri** birlikte listeler. İkinci grup için konum veya fiziksel model
uydurulmaz. Olay, açık/incelemede olay ve çalışma sayıları seçilen ekipmanın
tüm kalıcı kayıtlarından hesaplanır. Son çalışma, kayıt sırasına göre belirlenir;
bu zaman bir canlı cihaz bağlantısının göstergesi değildir.

## Yerel yapılandırma

API yapılandırmasının isteğe bağlı `assets` alanı, başlangıçta doğrulanan
1–100 tanım içerir. Yapılandırma dosyasının mevcut 16 KB sınırı da geçerlidir.
Varsayılanlar iki sentetik ünite ve bir saha ekipmanıdır. İki sentetik ünite aynı tek
bölgeli 10 kW modelin bağımsız koşumudur; ikinci ünitenin önerilen yükü 6 kW / `batch`,
birincininki 4,2 kW / `cyclic` olarak tanımlıdır. Aralarında ısıl etkileşim modellenmez.

### Saha ekipmanı (uygulama 0.25.0)

`"source": "site"` olan bir tanım yalnız saha verisini tutar: panelden yüklenen CSV
dosyaları. İkiz modeli yoktur (`model` boş kalır); hazır senaryo ve aktarım deneyi bu
ekipmanda reddedilir (422), genel `/analyses` yoluna sentetik pencere de gönderilemez.
Böylece saha ve sentetik kayıtlar aynı ekipmanda karışmaz. Varsayılan saha ekipmanı
`site-upload-01`, "Saha verisi (yüklenen)" adını taşır; CSV yükleme yolu `asset_id`
verilmezse ona yazar ve panelin CSV kartı onu önceden seçer. Yapılandırmada saha ekipmanı
yoksa panel dosyayı seçilen herhangi bir üniteye kaydeder ve bunu kartta yazar.

```json
{"asset_id":"site-crac-03","name":"CRAC 3","location":"Salon B","source":"site","timezone":"Europe/Istanbul"}
```

Yapılandırmada `assets` alanı verilirse varsayılanların yerine geçer: saha ekipmanı
istenirse bu listeye de yazılmalıdır.

Mevcut anahtarları değiştirmeden yalnızca `assets` alanı eklenebilir:

```json
{
  "assets": [
    {"asset_id":"synthetic-unit-01","name":"Pilot ünite","location":"Sentetik alan","default_conditions":{"workload":"cyclic","baseline_load_kw":4.2,"ambient_c":30,"fan_response_s":6}}
  ]
}
```

### Tesis başına analiz ayarları (motor 0.9.0) ve saat dilimi

Her tanım isteğe bağlı bir `analysis` bloğu taşıyabilir. Verilen değer o ekipmanın
analizlerinde motor varsayılanının yerine geçer; verilmeyen değer varsayılanda kalır.
Blok yoksa analiz önceki sürümle birebir aynıdır.

| Alan | Varsayılan | Anlamı |
|---|---|---|
| `nominal_cooling_kw` | 10 | Anma soğutma kapasitesi (kW); kapasite notu ve soğutma kuralları |
| `nominal_airflow_m3s` | 2,5 | Anma hava debisi (m³/s) |
| `temperature_resolution_c` | yok | Sıcaklık sensörlerinin çözünürlüğü (°C); donma kuralı bunu en küçük ölçüm adımı sayar |
| `high_inlet_c` | 27 | Yüksek giriş sıcaklığı eşiği (°C) |
| `temperature_rise_c` | 1 | Pencere içinde anlamlı sıcaklık artışı (°C) |
| `sensor_disagreement_c` | 2 | Giriş ve referans sensörü arasındaki izinli fark (°C) |
| `capacity_use_ratio` | 0,7 | BT yükü / kapasite oranı; bunun üstünde "kapasite sınırda" notu |

```json
{"asset_id":"site-crac-03","name":"CRAC 3","location":"Salon B","source":"site","timezone":"Europe/Istanbul","analysis":{"nominal_cooling_kw":40,"temperature_resolution_c":0.5,"high_inlet_c":25}}
```

İsteğe bağlı `timezone` (IANA adı, ör. `Europe/Istanbul` veya `UTC`) panelde CSV
yüklerken ofseti olmayan zaman damgaları için önceden seçilen saat dilimidir;
tanınmayan ad başlangıçta reddedilir. Verilmezse panel Europe/Istanbul'u önerir.
Panel bu ayarları ekipman kartında, ekipman sayfasında ve yeni analiz sayfasında, her
değerin tesis ayarı mı motor varsayılanı mı olduğunu belirterek gösterir.

Kullanılan politika her kayıtta saklanır; replay ayarlar sonradan değişse de kayıttaki
politikayı kullanır. Sentetik ikiz 10 kW'lık tek bölgedir: sentetik bir ünitede
kapasiteyi veya debiyi değiştirmek o ünitenin kendi senaryolarını analizle uyumsuz
yapar. Bu ayarlar API ile gönderilen ya da panelden CSV olarak yüklenen saha verisi
içindir. Ölçüm: çözünürlük ayarının etkisi
[THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) bölüm 3'te.

Bu örnek tek başına tam API yapılandırması değildir; mevcut `database`,
`read_token` ve `write_token` korunmalıdır. Tanım değişiklikleri sunucu yeniden
başlatılınca yüklenir. Kimlikler benzersiz ve URL güvenli olmalıdır; eski
istemciler için `synthetic-unit-01` tanımı zorunludur. Kaynak `synthetic` ya da
`site` olabilir; URL, PLC adresi veya kontrol komutu kabul edilmez.
Tanımlar panelden değiştirilemez; kişisel kullanıcı/izin sistemi veya
konfigürasyon değişikliği denetim geçmişi bu sürüme dahil değildir.

Tanımdan çıkarılan bir ekipmanın geçmişi silinmez: katalogda gözlenen kimlik
olarak kalır. Bu kimlikle yeni hazır senaryo/aktarım deneyi açılmaz. İsim ve
konum güncel katalog metadatasıdır; geçmiş ekipman adı snapshot'ı değildir.
Kaydedilen üretim koşulları ve analiz girdileri ise değişmez.

## HTTP ve panel

- `GET /api/v1/assets?limit=10&offset=0`: yapılandırılmış ve gözlenen kimlikler;
  benzersiz kimliğe göre sıralı, sınırlı sayfa.
- `GET /api/v1/assets?configured_only=true&limit=100`: deney seçicisinin tüm
  yapılandırılmış hedefleri; gözlenen kimlikler bunları sayfadan dışlayamaz.
- `GET /api/v1/assets/detail?asset_id=...`: tanım, sayaç ve 11 kanonik sensör
  etiketi, birimi ve örnek kalite aralığı. Özel karakterli eski kimlikler için
  sorgu değeri URL kodlanır; SQL değerleri parametre olarak bağlanır.
- `GET /api/v1/incidents?asset_id=...`: aynı ekipmana ait sayfalanmış olaylar;
  isteğe bağlı mevcut `status` ve `pending` filtreleriyle birlikte çalışır. "Açık /
  incelenen" sayacı, açılışta otomatik kapatılan "belirti yok" olaylarını saymaz.

Okuma anahtarı bu yolları kullanabilir. Hazır senaryo ve aktarım API'leri yazma
anahtarı ve yapılandırılmış `asset_id` ister; alan atlanırsa eski varsayılan
korunur. Dinamik koşullar ekipman varsayılanlarının üzerine açık alanlarla
uygulanır. Referans model seçildiğinde eski sabit üreticinin davranışı korunur.
Genel `/analyses` yolu eski ad hoc sentetik pencereleri kabul etmeye devam eder;
bu yoldaki yeni kimlik kataloğa otomatik fiziksel tanım eklemez.

Panelde **Ekipmanlar → ekipman → analiz/aktarım → rapor → ekipman** akışı vardır.
Seçilen ekipmanın son kayıtlı penceresi, zaman grafiği, son değerleri, pencere
başına eksik ölçüm sayısı ve olayları gösterilir. Son değer eksikse önceki
değerle doldurulmaz. Üretici emniyet sınırı veya PUE iddiası yapılmaz.

## Uyumluluk

Bu belgedeki katalog SQLite şemasını değiştirmedi (şema 2'deki tek değişiklik teknisyen
geri bildirimi sütunudur; [HISTORY.md](HISTORY.md)). Eski ayarlar varsayılan katalogla açılır; eski
üretim metadatasında olmayan ekipman kimliği varsayılan kimlikle yüklenir.
`transport-1.0` parmak izi, eski varsayılan ekipman anahtarını normalleştirerek
korunur. Yeni ekipmanın üretim metadatası, penceresi ve akış yapılandırması aynı
kimliği taşımak zorundadır. Ajanlar katalog adını veya arıza senaryosunu girdi
olarak almaz; analiz motoru 0.4.0 korunur. Geçmiş vaka sorgusu sayfalanmadan önce
ekipmana göre süzülür; başka ekipman kayıtları ilgili eski vakaları dışlayamaz.
