# Çevrimdışı deney ve değerlendirme protokolü

Bu modül tek bir manifestte tanımlanan sentetik vakaları üç deterministik
yöntemle karşılaştırır. LLM, eğitim servisi, şirket verisi veya PLC kullanmaz.

## Çalıştırma

```sh
uv sync --locked --extra dev --no-editable
.venv/bin/canovatwin-evaluate run examples/evaluation/synthetic-v2.json --split test --output-dir .local/evaluation/run-001
```

`synthetic-v2.json` aynı vakaları `evaluation-1.1` ile, yani analiz modelinin bilmediği tesis sapması ve sayaç hatalarıyla (`dynamic-1.1`) üretir. `synthetic-v1.json` (`evaluation-1.0`) önceki sonuçlarla birebir karşılaştırma için değiştirilmeden korunur.

Özel bir başlangıç dosyası oluşturmak için:

```sh
.venv/bin/canovatwin-evaluate template --output experiment.json
```

Örnek manifest 66 vaka içerir: her split için 11 senaryo × 2 işletim/enjeksiyon
koşulu. `test` seçimi 22 vaka × 3 yöntem = 66 yürütmedir. `train` ve `validation`
ayrı komutlarla seçilebilir; bunlar otomatik eğitim veya eşik ayarlama yapmaz.

Çıkış kodları: 0 yürütme tamamlandı; 1 en az bir çalışma bloke oldu (rapor yine
üretilir); 2 giriş/dosya hatası. Düşük teşhis puanı işlem hatası değildir.

## Manifest ve izolasyon

`schema_version=1.0`, `generator_version=evaluation-1.0`, kaynak ve MIT lisansı,
veri kümesi kimliği ve vaka listesi kaydedilir. Her vaka split, tarafsız case_id,
senaryo, seed, başlangıç, örnek sayısı, işletim koşulları ve enjeksiyon ayarları taşır.

- Train/validation/test seed kümeleri ayrıdır. Aynı seed bir split içinde farklı
  senaryolarda kullanılabilir; başka split'e geçemez.
- Yinelenen vaka kimlikleri ve aynı üretim yapılandırması reddedilir.
- Değerlendirmeden önce bütün split'ler üretilip telemetri içerikleri karşılaştırılır.
  Kimlik veya mutlak tarih değiştirerek aynı seriyi başka kümeye kopyalamak reddedilir.
- Uzmanlara yalnızca `AnalysisRequest` içindeki telemetri ve inceleme saati ulaşır.
  Senaryo, gerçek etiket, seed, split ve enjeksiyon parametreleri aktarılmaz.
- mvp12 sabit demo notları kullanır; train/validation/test vakaları geçmiş eşleme
  girdisine veya belge kaynağına taşınmaz. Otomatik optimizasyon yapılmaz.
- Manifest en fazla 2 MB, 300 vaka; vaka 60–600 örnektir. Bu sınırlar kaynak
  kullanımını sınırlar, harici/güvenilmeyen kod için süreç izolasyonu sağlamaz.

## Enjeksiyonlar

- `onset_fraction`: pencerenin 0,10–0,85 aralığında arıza başlangıcı.
- `severity`: 0,25–1,00; fan/soğutma kaybı, yük, sensör bias ve salınım şiddeti.
- `sensor_noise_c`: giriş sensöründe ±0–0,5 °C tekdüze gürültü.
- `missing_fraction`: yalnızca sensor_missing senaryosunda, başlangıç sonrası
  her giriş sıcaklığı örneğinin kayıp olma olasılığı (0,20–1,00).

Kayıp sensör için ayrı rastgele sayı akışı kullanılır; eksik ölçüm oranı fiziksel
IT yükünü veya termal yörüngeyi değiştirmez. `dynamic-1.0` API/panel üretimi eski
algoritmasıyla korunur. 33 tarihsel senaryo/profil kontrolü tüm ölçüm serisini
0,001 birim duyarlıkta karşılaştırır; farklı işletim sistemlerindeki matematik
kütüphaneleri son bitlerde ayrılabildiği için ham JSON byte hash'i taşınabilir
bir regresyon ölçütü değildir.
Haberleşme kaybında eski modelin en az 61 saniye gözlem gecikmesi varsayımı sürer.

## Yöntemler

- `threshold`: ajan araçları veya supervisor kullanmayan basit eşik karşılaştırıcısı.
  Sensör ayrışması 2 °C, yük artışı 2 kW, fan farkı 15 yüzde puan, debi/kapasite
  oranı 0,65; yüksek sıcaklık 27 °C. Kayıp oranı %20 ve eskilik 60 saniye.
  Bu değerler demo başlangıcıdır, test kümesine göre ayarlanmaz.
- `core6`: mevcut altı uzmanlı yönlendirme.
- `mvp12`: mevcut on iki uzmanlı akış; sabit yerel notlar, eleştiri ve what-if.

Basit eşik yöntemi klasik ML modeli değildir. Motor 0.5.0'dan itibaren core6 ve
mvp12 adaylarını dijital ikiz verisiyle eğitilmiş imza sınıflandırıcısı sıralar
([LEARNING.md](LEARNING.md)). Tek LLM/24/36 rollü mimarilerin deneyleri sonraki
çalışmalardır.

## Metrikler ve paydalar

Alarm pozitifliği `needs_review` veya `insufficient_data` sonucudur. Ground truth
normal senaryoda boş, diğerlerinde arıza etiketleridir. Birleşik arıza, fan kaybı
ve soğutma kaybı olarak iki ilkel etikete açılır. Yöntemlere doğru cevap verilmez.

- Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN).
- Yanlış alarm = FP/(FP+TN); örnek manifestte yalnızca iki normal test vakası
  vardır. Sıfır yanlış alarm genellenebilir sıfır risk iddiası değildir.
- Adaylar çok etiketli değerlendirilir. Macro F1, gerçek veya tahmin desteği olan
  etiketlerin F1 ortalamasıdır; hiç görülmeyen etiketler ortalamaya girmez.
- Top-3, arızalı vaka başına ilk üç adayda kapsanan gerçek etiket payının
  ortalamasıdır. Mevcut kural sırası kullanılır; olasılığa göre sıralama değildir.
- `blocked` kayıtlar kaybolmaz: toplam, skorlanan, bloke sayıları ve coverage
  raporlanır. Sınıflandırma puanları yalnızca tamamlanan çalışmalara koşulludur.
  Daha yüksek F1 fakat düşük coverage daha iyi yöntem kanıtı değildir.
- `insufficient_data` başarılı güvenli çekimserliktir; alarm sayılır. Hipotez
  üretilmezse aday recall'ına katkı yapmaz; hata veya kök neden başarısı sayılmaz.
- p50/p95, sıralı sürelerde doğrusal ara değer hesabıdır; aynı makinede tek koşu
  gözlemidir. Ortalama aktif rol sayısı yalnızca tamamlanan rolleri sayar.
- Kanıt kapısı oranı mevcut iç denetimin geçtiğini gösterir; bağımsız kaynak
  doğruluğu ölçümü değildir. Baseline için uygulanamaz (`null`).
- MAE/RMSE yalnızca model ölçümü olan tamamlanmış mvp12 vakalarında ortalanır;
  örnek sayısı ayrıca verilir. `evaluation-1.0` vakalarında model ile tesis aynı
  denklemlerden geldiği için hata 0'dır (öz-tutarlılık); `evaluation-1.1` vakalarında
  analiz modelinin bilmediği parametrelerle üretilmiş tesise karşı ölçülür.
- Paydası olmayan oranlar 0 veya 1 uydurmak yerine `null`/`n/a` olur.

## Çıktılar

Yeni klasörde `manifest.json`, `report.json`, `cases.csv`, `summary.md` oluşur.
Var olan klasör veya manifestin üzerine yazılmaz. Disk hatasında kısmi çıktı
oluşabilir; komut hata döndürür ve bu klasör tamamlanmış koşu olarak kullanılmaz.

Manifest, kaynak Python dosyaları ve teknik sonuçlar için SHA-256 kaydedilir.
`result_sha256` süreleri dışarıda bırakır; aynı kod/girdi/çalışma ortamında tekrar
karşılaştırması içindir. CSV bütün vaka/yöntem sonuçlarını, blokaj kodlarını ve
telemetri girdi hash'lerini taşır. Ham şirket verisi aktarımı bu protokolde yoktur.

## Taban çizgisi karşılaştırması (tez tartışması)

Dış incelemede belirtildiği gibi, motor 0.4.0'da basit eşik yöntemi aday
tahmininde ajanlardan **daha iyiydi**; ajanların üstünlüğü yalnızca alarm
yakalamadaydı. Bu sonuç gizlenmez, aşağıda hem önceki hem güncel sayılar verilir.

Test bölümü, 22 vaka (20 arızalı, 2 normal):

| Yöntem | Motor | Alarm recall | Yanlış alarm | Aday macro F1 | Top-3 recall |
|---|---|---|---|---|---|
| threshold | — | 0,70 (14/20) | 0/2 | **0,715** | 0,675 |
| core6 | 0.4.0 (kurallar) | 1,00 (20/20) | 0/2 | 0,601 | 0,750 |
| mvp12 | 0.4.0 (kurallar) | 1,00 (20/20) | 0/2 | 0,649 | 0,750 |
| core6 | 0.6.0 (sınıflandırıcı) | 1,00 (20/20) | 0/2 | 1,000 | 1,000 |
| mvp12 | 0.6.0 (sınıflandırıcı) | 1,00 (20/20) | 0/2 | 1,000 | 1,000 |

`synthetic-v1` ve `synthetic-v2` manifestleri motor 0.6.0'da aynı sınıflandırma
sonuçlarını verir; v2'de mvp12 model hatası ortalama MAE 0,029 °C / RMSE 0,035 °C
(16 vaka), v1'de 0'dır.

**Neden kurallar eşikten geriydi?** Kural tabanlı B03, bir belirti birden çok
arızayla uyumluysa hepsini aday gösteriyordu (örneğin fan kaybında fan uyumsuzluğu,
hava yolu kısıtı ve soğutma kaybı birlikte). Bu, alarmı kaçırmamayı sağladı ama
yanlış aday sayısını artırıp macro F1'i düşürdü. Eşik yöntemi ise tek ve dar bir
kural uyguladığı için daha az aday üretti: doğruyu daha seyrek buldu (Top-3 0,675)
ama yanlış aday da az üretti.

**Güncel 1,00 sonucunu nasıl okumalı?** Bu bir üst sınırdır, kanıtlanmış saha
başarısı değildir:

- Sınıflandırıcı aynı dijital ikiz ailesinden üretilmiş veriyle eğitildi. Tohum
  aralıkları ayrık olsa da test vakaları eğitim dağılımının içindedir.
- 22 vaka küçüktür: 20/20 alarm recall'ın %95 Wilson aralığı 0,84–1,00, eşiğin
  14/20 değeri için 0,48–0,86'dır. İki normal vakada 0/2 yanlış alarmın üst sınırı
  0,66'dır, yani yanlış alarm oranı hakkında neredeyse hiçbir şey söylemez.
- Daha güçlü kanıt, sınıflandırıcının 4.000 pencerelik ayrık test kümesidir: macro
  F1 %95,2, alarm recall %99,0, yanlış alarm 8/454 = %1,8 (%95 aralığı
  %0.9–%3.4). Fan kaybı ve fan uyumsuzluğu bu kümede %80–81'de kalır
  ([training/fault-signature-v2.md](training/fault-signature-v2.md)).
- Eşik yöntemi dijital ikize göre ayarlanmadı. Adil bir karşılaştırma için aynı
  eğitim bölümünde ayarlanmış bir eşik veya ağaç modeli taban çizgisi eklenmelidir.

Tek sayfalık özet: [THESIS_CONCLUSION.md](THESIS_CONCLUSION.md).

Tezde savunulabilir iddia şudur: çok uzmanlı akış, sentetik ikizde alarmı
kaçırmaz ve öğrenilmiş imzayla aday sıralamasını belirgin biçimde iyileştirir;
saha doğruluğu ise henüz ölçülmemiştir.

## Gerçek veriyle doğrulama: bugünkü durum

Bugüne kadar **etiketli gerçek tesis verisi ile hiçbir doğrulama yapılmadı.**
Elimizde olanlar:

- Dış CSV pencereleri sözleşmeyle içe alınabilir ve analiz edilebilir
  ([DATASET_INTAKE.md](DATASET_INTAKE.md)); bu bir veri yolu testidir, doğruluk ölçümü değildir.
- AAU sunucu odası açık veri kaydından (CC BY 4.0) 1.521 gerçek sıcaklık çifti
  içe alınır; yalnızca iki kanal vardır ve arıza etiketi yoktur, bu yüzden teşhis
  puanı üretilemez ([PROJECT_STATUS.md](PROJECT_STATUS.md)).
- `canovatwin-site-rows` bakım kayıtlarından etiketli pencere üretir;
  `canovatwin-train --site-rows … --min-site-test-macro-f1 0.9` saha test
  bölümünde hedef tutmazsa modeli kurmaz ([LEARNING.md](LEARNING.md)).

- **LBNL AFDD halka açık deney verisi (4 Aralık 2026):** 62 gerçek klima santrali / çatı
  ünitesi gününde (44 arızalı, 18 arızasız) eşik, core6 ve mvp12 yöntemleri **hiç teşhis
  üretmedi** (0/44, `insufficient_data`). İlk çalıştırmada ölçülmeyen kanallar sensör
  kaybı sayıldı ve 62 günün tamamında, arızasız günler dahil, yanlış "sensör kaybı" adayı
  çıktı. Pencereye ölçülmeyen kanal beyanı eklendikten sonra bu aday 1/62 güne indi; o
  gün ölçülen debi kanalı gerçekten 27 dakika boş. Ayrıntı ve betimsel sinyal kontrolü:
  [PUBLIC_DATA_LBNL_AFDD.md](PUBLIC_DATA_LBNL_AFDD.md).
- Dış incelemede sentetik pencerelere ±%8 sensör hatası ve gürültü eklendiğinde yanlış
  alarm görülmedi; 1 °C ve üzeri sensör sapması yakalandı, **0,5 °C sapma yakalanmadı**.

Gerçek veri geldiğinde ölçülecekler: saha test bölümünde aday macro F1 ve alarm
recall, normal işletimde saatlik yanlış alarm, başlangıç anı tahmin hatası ve
D06 model hatasının ekipman profiliyle kalibrasyon sonrası değeri. Bu ölçümler
olmadan panel ve raporlar "sentetik doğrulama" ifadesini kullanır.

## Sınırlar ve sonraki doğrulama

Ayrı seed, bağımsız saha verisi değildir. Üretici ile analiz aynı projeden gelir;
normal/arıza çeşitliliği sınırlıdır, test kümesi küçüktür. Başarı için keyfi F1
barajı belirlenmedi. Açık veri uyarlama, izin/lisans manifesti, zaman/ekipman
ayrımı, daha geniş seed kümeleri, güven aralıkları, eğitimli baz modeller ve
mimari ablation deneyleri yol haritasında açık kalır. Test kümesi sonuçlarına
bakılarak eşiğin tekrar ayarlanması bu raporu bir doğrulama raporuna dönüştürmez.
