# Halka açık gerçek veri denemesi: LBNL AFDD deney verileri

4 Aralık 2026 · Motor 0.6.0 · Betik `scripts/experiments/lbnl_afdd_review.py`

## Kaynak

**Data Sets for Evaluation of Building Fault Detection and Diagnostics Algorithms**,
[OpenEI 910](https://data.openei.org/submissions/910), DOI
[10.25984/1824861](https://doi.org/10.25984/1824861). Lisans **CC BY 4.0**.
Hazırlayanlar: LBNL, PNNL, NREL/ORNL, Drexel Üniversitesi (ASHRAE RP-1312). Ham veri bu
depoda yer almaz.

İndirilen ZIP dosyasının SHA-256 değeri:
`68c58568e3f0e4e7d0f0de3194a2ce7ca80703c057325ee402a94d3eab5a76c1`.

Yalnızca **fiziksel deney** dosyaları kullanıldı. Simülasyon dosyaları (`MZVAV-1`,
`MZVAV-2-2`) bilinçli olarak dışarıda bırakıldı.

| Dosya | Tesis | Gün (08:00–17:59) | Arızalı | Arızasız |
|---|---|---|---|---|
| `SZCAV.csv` | LBNL FLEXLAB X3A klima santrali, Berkeley | 15 | 14 | 1 |
| `SZVAV.csv` | LBNL FLEXLAB X3A klima santrali, Berkeley | 11 | 7 | 4 |
| `MZVAV-2-1.csv` | ASHRAE RP-1312 ERS AHU-A, Iowa | 15 | 2 | 13 |
| `RTU.csv` | ORNL FRP-2 çatı tipi ünite, Tennessee | 21 | 21 | 0 |
| **Toplam** | | **62** | **44** | **18** |

Ölçümler dakikalık; etiket yayıncının gün bazındaki "Fault Detection Ground Truth"
sütunudur. Arıza gece yarısı uygulanır ve gün boyu sürer, bu yüzden pencere içinde bir
başlangıç anı yoktur ve **başlangıç tahmini bu veriyle ölçülemez**. Saat dilimleri CSV'de
yazmadığı için tesis konumundan çıkarılmış, açıkça beyan edilmiş yorumlardır.

### Veride gözlenen tutarsızlıklar

- `RTU.csv` içinde hiç arızasız gün yok; bu tesiste yanlış alarm ölçülemez. Envanterde
  listelenmeyen arızalı günler de var.
- `MZVAV-2-1.csv` içinde 30 Ağustos 2007 envanterde "ısıtma vanası kaçağı, 3. kademe"
  olarak geçiyor, fakat CSV etiketi 0 (arızasız). Bu deneyde CSV etiketi kullanıldı.
- Arızaların çoğu ısıtma vanası, dış hava damperi veya kontrol programıyla ilgili. Bu
  projenin arıza kataloğuyla doğrudan örtüşen tek aile soğutma vanası (9 gün) ve
  kondenser kirlenmesidir.

## Kanal eşlemesi

| Sözleşme alanı | Klima santrali (AHU) | Çatı tipi ünite (RTU) |
|---|---|---|
| `supply_c` | Besleme havası sıcaklığı (°F → °C) | Besleme havası sıcaklığı |
| `return_c` | Dönüş havası sıcaklığı | Dönüş havası sıcaklığı |
| `ambient_c` | Dış hava sıcaklığı | — |
| `fan_command_pct` | Besleme fanı hız sinyali × 100 | — |
| `airflow_m3s` | — | Hacimsel debi (cfm → m³/s) |
| `inlet_c` | sıkı: —; vekil: besleme havası | sıkı: —; vekil: besleme havası |
| IT yükü, fan geri bildirimi, soğutma gücü, nem, referans sensör | — | — |

**Vekil eşleme** besleme havasını soğuk koridor giriş sıcaklığı yerine koyar. Bu bir
duyarlılık denemesidir, anlam eşleşmesi değildir.

## Sonuç 1: Sistem olduğu gibi bu veride teşhis üretmiyor

Eşik yöntemi, core6 ve mvp12, iki eşlemede de **62 günün 62'sinde `insufficient_data`**
döndürdü.

| Ölçüm | Değer | %95 Wilson aralığı |
|---|---|---|
| Teşhis içeren sonuç (`needs_review`), arızalı günler | 0/44 | 0,00–0,08 |
| Teşhis içeren sonuç, arızasız günler | 0/18 | 0,00–0,18 |
| Herhangi bir alarm (veri yetersiz dahil), arızalı günler | 44/44 | 0,92–1,00 |
| Herhangi bir alarm, arızasız günler | 18/18 | 0,82–1,00 |

"Alarm" oranı bu nedenle anlamsızdır: sistem her günü aynı biçimde reddeder ve arızalı
günü arızasızdan ayırmaz.

**Nedenler:**

1. **Ölçülmeyen kanal ile kaybolan sensör ayrılmıyordu.** Bu tesislerde IT yükü, fan geri
   bildirimi ve soğutma gücü hiç ölçülmez. İlk çalıştırmada A02 bunları eksik ölçüm saydı
   ve B03, arızasız 18 gün dahil **62 günün tamamında "sensör kaybı (F03)" adayı** önerdi.
   Bu bir yanlış teşhisti ve gerçek veri denemesinin ortaya çıkardığı en önemli kusurdu.
   Aşağıdaki "Düzeltme" bölümünde giderildi.
2. **Veri merkezi varsayımı:** Kalite kapısı besleme havasının dönüşten soğuk olmasını
   bekler. Bina santralinin ısıtma modunda bu tersine döner; 7 gün "hava sıcaklığı sırası
   ihlali" aldı.
3. **Öğrenilmiş sınıflandırıcı uygulanamaz:** Dijital ikizin özniteliklerinden fan geri
   bildirimi, IT yükü ve soğutma gücünü ister. Bu veri setinde o kanallar yok.

## Düzeltme: ölçülmeyen kanalların beyanı

Pencere sözleşmesi (`TelemetryWindow`) artık isteğe bağlı bir `unmeasured` alanı taşır:
kaynağın **hiç ölçmediği** kanalların listesi. Kurallar:

- Beyan edilen kanal pencerede tek bir değer bile taşıyamaz; aynı kanal iki kez yazılamaz.
- A02 bu kanalları eksik ölçüm saymaz. Bunun yerine `QUALITY_UNMEASURED_CHANNELS`
  ("Ölçülmeyen kanallar") bulgusu yazar. Pencere yine kullanılamaz sayılır ve sonuç
  `insufficient_data` kalır, fakat sensör kaybı adayı çıkmaz.
- Beyan edilmiş, yani ölçülen bir kanal pencere içinde boşalırsa bu hâlâ eksik ölçümdür
  ve F03 adayı üretir.
- Eşik yöntemi de ihtiyaç duyduğu bir kanal beyan edilmişse F03 demeden çekimser kalır.
- Alan boşken JSON'a yazılmaz. Mevcut pencerelerin baytları, kimlikleri ve olay
  numaraları değişmez.
- Dış veri inceleme aracı (`canovatwin-dataset --review-partition`) manifestte eşlenmeyen
  kanalları otomatik olarak beyan eder.

Aynı 62 gün, aynı yöntemler ve iki eşleme ile önce/sonra:

| Ölçüm (her yöntem ve eşleme için aynı) | Beyan yok (ilk çalıştırma) | Beyan var |
|---|---|---|
| Sonuç durumu | 62/62 `insufficient_data` | 62/62 `insufficient_data` |
| F03 "sensör kaybı" adayı olan gün | **62/62** (arızasız 18 gün dahil) | **1/62** |
| `QUALITY_MISSING_VALUES` | 62 gün | 1 gün |
| `QUALITY_UNMEASURED_CHANNELS` | — | 62 gün |
| Hava sıcaklığı sırası ihlali | 7 gün | 7 gün |
| Teşhis içeren sonuç (`needs_review`) | 0/44 arızalı, 0/18 arızasız | 0/44, 0/18 |

Kalan tek F03 doğru bir tespittir: 14 Aralık 2017'de çatı tipi ünitenin **ölçtüğü** debi
kanalı 14:34'ten sonra 27 dakika boyunca `NA` değer verir. Eşik yöntemi kanal beyanı olan
pencerede aday üretmez.

Bu düzeltme teşhis kapsamını artırmaz. Sistem bu veride hâlâ arıza bulmuyor, fakat artık
yanlış bir arıza da iddia etmiyor ve nedenini doğru söylüyor: "kaynak gerekli kanalları
ölçmüyor". Hava sıcaklığı sırası kontrolü değiştirilmedi. Mesajı soğutma modunu ve sensör
eşlemesini incelemeyi zaten söyler ve aday üretmez.

### Ölçülen kanallarda anormallik (motor 0.10.0)

Motor 0.10.0, eksik kanallı kaynakta ölçülen giriş sıcaklığının artışını (ilk üçte
birden son üçte bire en az 1 °C) veya yüksek değerini (en az 27 °C) neden belirtmeden
"inceleme gerekli" diye bildirir. Aynı 62 gün yeniden çalıştırıldı:

- Sıkı eşleme: giriş sıcaklığı kanalı yok; sonuç değişmedi (62 gün "veri yetersiz").
- Vekil eşleme, core6 ve mvp12: 44 arızalı günün 1'i "inceleme gerekli" (SZVAV,
  2017-09-15, ısıtma serpantini vanası %50'de takılı; besleme havası 27 °C'ye ulaştı),
  18 arızasız günün 0'ı. Eşik yöntemi 0/44.
- Besleme havasının ilk üçte birden son üçte bire değişimi arızasız günlerde −3,05 ile
  0,84 °C (ortanca −0,06), arızalı günlerde −5,21 ile 0,81 °C (ortanca −0,27). Kontrolör
  telafi ettiği için 1 °C artış hiçbir günde görülmedi.

### Ölçülen kanallarda belirti yok (motor 0.11.0)

Motor 0.11.0, eksik kanallı kaynakta ölçülen kanallarda anormallik yoksa "veri yetersiz"
sonucuna `PARTIAL_CLEAR` gözlemini ekler; panel bunu "Ölçülen kanallarda belirti yok
(kısmi kapsam)" diye gösterir ve olayı otomatik kapatır (uygulama 0.25.0). Aynı 62 gün
yeniden çalıştırıldı; skorlar, durumlar, adaylar ve kapsam 0.10.0 ile aynıdır.

| Eşleme / yöntem | Arızasız günde `PARTIAL_CLEAR` | Arızalı günde `PARTIAL_CLEAR` | Arızalı günde kuyruğa giren |
|---|---|---|---|
| Sıkı, core6 ve mvp12 | 0/18 | 0/44 | 44/44 (giriş sıcaklığı yok) |
| Vekil, core6 ve mvp12 | 18/18 | **35/44** | 9/44 |
| Eşik (iki eşleme) | 0/18 | 0/44 | 44/44 (kural kullanılmaz) |

Vekil eşlemede kuyruğa giren 9 arızalı günün 7'si hava sıcaklığı sırası ihlali, 1'i
eksik değer yüzünden "veri yetersiz", 1'i "inceleme gerekli" (SZVAV, 2017-09-15) sonucunu
aldı. Arızalı 35 gün "belirti yok" aldı, çünkü kontrolör telafi ettiği için arıza
ölçülen besleme havasında iz bırakmadı (yukarıdaki değişim aralıkları). Bu, kısmi
kapsamda otomatik kapatmanın bedelidir: "belirti yok", "arıza yok" demek değildir.
`report.json` yöntem başına `observation_days`, `days.csv` her gün için `observations`
sütununu taşır.

### Sakin sonucun koşulları (motor 0.12.0)

Motor 0.12.0, "belirti yok" sonucuna koşul ekler: pencere en az 60 s ve 30 örnek olmalı;
eksik kanallı kaynakta giriş donmamış ya da bütün pencerede tek değer göstermemiş olmalı,
5 °C'nin altına inmemeli ve dönüş ile besleme havası arasındaki fark ortalama 1 °C'nin
altında kalmamalı ([THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) bölüm 3). Aynı 62 gün
yeniden çalıştırıldı; `days.csv`'nin 372 gün/yöntem satırı ve `report.json` (sürüm ve
süreler dışında) 0.11.0 ile birebir aynıdır. Yukarıdaki tablo değişmez.

Eşikler bu veriye bakılarak da seçildi. Vekil eşlemede (giriş yerine besleme havası) en
düşük değer 6,67 °C'dir; 5 °C'nin altına inen gün yoktur. 10 °C alt sınır 18 arızalı günü
işaretlerdi (17'si RTU, 1'i SZVAV); RTU dosyasında arızasız gün olmadığından bu değerlerin
arızadan mı, olağan besleme sıcaklığından mı geldiği ayırt edilemez. Arızasız günlerde
dönüş ile besleme arasındaki en küçük ortalama fark 2,05 °C'dir. Girişin donmasını dönüş
havasına karşı denetlemek 13 arızasız MZVAV-2-1 gününün 10'unu yanlış işaretlerdi; motor
bu yüzden besleme havasını kullanır. Yeni koşullar 35 kaçırılmış arızalı günün hiçbirini
yakalamaz.

### Sakin sonucun üst sınırı (motor 0.13.0)

Motor 0.13.0, 12 saatten uzun pencereye "belirti yok" vermez (sistem denetimi bulgu 11;
[THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) bölüm 3). Bu verinin günleri 600 dakikalık
satırdır (08:00–17:59), yani 10 saatten kısadır; sınır onlara uygulanmaz. Aynı 62 gün
yeniden çalıştırıldı; `days.csv` birebir, `report.json` (sürüm ve süreler dışında)
0.12.0 ile aynıdır. Yukarıdaki tablo değişmez.

### Kanal kapsamı (motor 0.9.0)

Aynı 62 gün motor 0.9.0 ile yeniden çalıştırıldı ve her pencere için kanal kapsama
raporu üretildi. Kapsam her dosyada günden güne değişmedi:

| Dosya | Gün | Ölçülen kanal: sıkı / vekil eşleme | Teşhis edilebilen sınıf |
|---|---|---|---|
| SZCAV | 15 | 4/11 / 5/11 | F03, F08 |
| SZVAV | 11 | 4/11 / 5/11 | F03, F08 |
| MZVAV-2-1 | 15 | 4/11 / 5/11 | F03, F08 |
| RTU | 21 | 3/11 / 4/11 | F03, F08 |

Yalnız veri kalitesinden çıkarılan iki sınıf (eksik sensör verisi F03, haberleşme kaybı
F08) teşhis edilebilir. IT yükü, fan geri bildirimi ve soğutma gücü hiçbir dosyada
ölçülmüyor. Santrallerin vekil eşlemesinde kontrol salınımının (F09) okuduğu giriş
sıcaklığı ve fan komutu ölçülür, ama bu motor sürümü fiziksel teşhis için 11 kanalın
hepsini ister. Skorlar önceki çalıştırmayla aynıdır: 0/44 "inceleme gerekli", 62/62
"veri yetersiz". Rapor dosyasında `channel_coverage` alanı her dosya ve eşleme için
ölçülen kanalları ve her sınıfın gerekçesini verir.

## Sonuç 2: Arıza sinyali veride var mı? (betimsel kontrol)

Bu kontrol CanovaTwin yöntemi değildir. FLEXLAB dosyalarındaki besleme sıcaklığı ayar
noktalarıyla, besleme havasının [ısıtma, soğutma] ayar bandının dışına ne kadar çıktığını
ölçer.

| Arıza ailesi (FLEXLAB) | Gün | Sürenin %50'sinden fazlasında 1 K dışında |
|---|---|---|
| Soğutma vanası (sıkışma/kaçak) | 7 | 1 (yalnızca "tam kapalı") |
| Isıtma vanası | 8 | 7 (%5 kaçak görünmez) |
| Dış hava damperi | 6 | 0 |
| Arızasız | 5 | 0 (en yüksek pay %20) |

Toplamda bu basit kural arızalı FLEXLAB günlerinin **8/21**'ini (%95 aralığı 0,21–0,59)
ve arızasız günlerin **0/5**'ini (üst sınır 0,43) işaretler. Eşik veriye bakıldıktan sonra
seçildiği için bu bir doğrulama değil, keşif bulgusudur.

Okuma:

- Soğutmayı kesen arıza ("vana tam kapalı") ölçümlerde açıkça görünür: kontrolör vanayı
  ortalama %74 açmak istediği halde besleme havası ayar noktasının çok üstünde kalır.
- Soğutmayı artıran veya kontrolörün telafi ettiği arızalar (vana tam açık, %5–50
  kaçak, damper sıkışması) sıcaklıkta neredeyse iz bırakmaz. Bunları ayırmak için vana
  komutu ile ölçülen etki (debi, su sıcaklıkları, enerji) birlikte gerekir.
- Bu, projenin sentetik ikizdeki fan kaybı / uyumsuzluk sınırına benzer: pasif sıcaklık
  ölçümü, kontrolör tarafından telafi edilen arızaları gizler.

## Tez için sonuç

1. Sentetik ikizdeki 1,00 aday skoru ve %95 macro F1, gerçek bina verisine **taşınmadı**.
   Sistem bu veride 0/44 teşhis üretti. Bunun nedeni modelin "yanlış" tahmin etmesi değil,
   veri merkezi kanal sözleşmesinin bina santrali ölçümleriyle örtüşmemesidir.
2. Gerçek veri, sentetik testlerde görünmeyen bir kusur ortaya çıkardı: ölçülmeyen
   kanallar sensör kaybı olarak raporlanıyordu. Kanal beyanı (`unmeasured`) eklendi.
   Yanlış F03 adayı 62 günden 1 güne indi ve kalan gün gerçek bir veri kesintisi.
3. Halka açık, etiketli **veri merkezi** soğutma arızası verisi bulunamadı. Bina klima
   verisi yalnızca kısmi bir vekildir.
4. Saha doğruluğu ancak hedef tesisin kendi kanallarıyla ve bakım kayıtlarından
   etiketlenmiş pencerelerle ölçülebilir ([LEARNING.md](LEARNING.md), saha yeniden eğitimi).

## Tekrar üretme

1. [OpenEI 910](https://data.openei.org/submissions/910) sayfasından ZIP'i indirin.
2. ZIP'i ayrı bir klasöre açın.
3. Şu komutu çalıştırın:

```sh
.venv/bin/python scripts/experiments/lbnl_afdd_review.py RAW_DIR --output-dir .local/experiments/lbnl-afdd-910
```

Çıktı `report.json` (özet, aday, kalite bulgusu ve rapor gözlemi gün sayıları, kaynak
SHA-256'ları, kanal kapsamı, betimsel kontrol) ve `days.csv` (gün × eşleme × yöntem,
gözlem kodlarıyla) dosyalarıdır. Var olan klasörün
üzerine yazılmaz. İlk çalıştırmayı (kanal beyanı olmadan) yeniden üretmek için
`--no-declare-unmeasured` ekleyin.
