# Öğrenilmiş arıza imzası sınıflandırıcısı

3 Aralık 2026 · Motor 0.6.0 · Model `fault-signature-v2`

Kök neden adayları artık dijital ikizden üretilen etiketli veriyle eğitilmiş bir
sınıflandırıcıdan gelir. Kurallar yedek yol olarak korunur. Çalışma anında yeni
bağımlılık yoktur: model JSON olarak pakettedir ve saf Python ile çalışır. Eğitim
için yalnızca isteğe bağlı `numpy` gerekir.

## Akış

```mermaid
flowchart LR
  G[Dinamik ikiz 1.1 + ölçüm gürültüsü] --> Q[A02 kalite kapısı]
  Q --> F[34 fiziksel öznitelik]
  F --> M[MLP 34→64→9, softmax]
  M --> E[A03 kanıt: 9 olasılık + uzaklık]
  E --> B2[B02 FAULT_SIGNATURE bulgusu]
  E --> B3[B03 sıralı adaylar]
  E --> V[F03 yeniden hesap]
```

1. **Veri seti** (`learning/dataset.py`): her tohum bir senaryo, iş yükü, yük,
   ortam sıcaklığı, fan tepki süresi, arıza başlangıcı/şiddeti ve sensör gürültüsü
   çeker. Ardından ölçüm gerçekçiliği eklenir: kanal başına gürültü, ±%3 kazanç
   hatası ve ±0,3 °C referans sensör ofseti. Etiket değişmez. Eğitim, doğrulama ve
   test ayrı tohum aralıklarından gelir; aralıklar değerlendirme manifestiyle
   çakışmaz (test ile korunur). v2 veri seti (`twin-dataset-1.1`) gizli tesis
   sapmalı `dynamic-1.1` üreticisini kullanır. Eğitim ve doğrulama pencerelerinin
   yaklaşık %10'u eski referans üreticiden gelir; böylece fan gecikmesi olmayan
   kayıtlar da tanınır. Test bölümüne referans penceresi hiç girmez.
2. **Öznitelikler** (`learning/features.py`): erken/geç pencere farkları, birim
   bağımsız verim oranları (nominal debi ve kapasiteye göre) ve fan dinamiği
   kimliklendirmesi. Fan geri bildirimi, gecikmesi telafi edilmiş komuta karşı
   uydurulur: kapasite kaybı kazancı düşürür (ofset ≈ 0), sürücü/geri bildirim
   uyumsuzluğu sabit hıza çeker (pozitif ofset). İkiz fiziği birebir geri elde
   edilir: kayıpta kazanç 1−0,55·şiddet, uyumsuzlukta 1−şiddet ve ofset 0,2·şiddet.
3. **Model** (`learning/training.py`): iki gizli boyut ve iki L2 değeri arasında
   doğrulama log-kaybıyla seçim; erken durdurma; karar eşikleri doğrulama
   kümesinde, %2 yanlış alarm bütçesi altında macro F1 en yüksek olacak şekilde
   seçilir. Bütçe, nokta tahmine değil yanlış alarm oranının %95 Wilson üst
   sınırına uygulanır; v1'de doğrulamada %1,5 olan oran testte %2,6'ya çıkmıştı. Test kümesi her seçim dondurulduktan sonra bir kez puanlanır.
4. **Çıkarım** (`learning/model.py`): artefaktın SHA-256'sı koda sabitlenmiştir.
   Değiştirilmiş veya farklı özniteliklerle eğitilmiş model yüklenmez. Eğitim
   aralığından çok uzak pencereler (|z| > 25) dağılım dışı sayılır; o zaman adaylar
   kurallardan üretilir ve rapor bunu belirtir.

## Sonuçlar

Modelin hiç görmediği 4.000 test penceresi (dinamik ikiz, ölçüm gürültüsüyle):

| Ölçüm | Test |
|---|---|
| Ölçüm | v1 | v2 |
|---|---|---|
| İlk tahminde doğru sınıf | %93,9 | %94,8 |
| Doğru sınıf ilk iki tahminde | %99,8 | %99,7 |
| Arıza kümesi macro F1 | %94,6 | %95,2 |
| Arıza yakalama (alarm recall) | %99,4 | %99,0 |
| Yanlış alarm (normal pencerede) | %2,6 | %1,8 (8/454) |
| Kalibrasyon hatası (ECE) | 0,016 | 0,005 |

v2 sınıf bazında: hava yolu kısıtı, sensör sapması, kontrol salınımı, soğutma
kaybı ve birleşik arıza %99–100; yük artışı %97,3; normal %96,0. Ayrıntılı tablo
ve karışıklık matrisi: [training/fault-signature-v2.md](training/fault-signature-v2.md)
(v1 kaydı: [training/fault-signature-v1.md](training/fault-signature-v1.md)).

Paketteki 22 vakalık değerlendirme setinde core6 ve mvp12 aday macro F1 değeri
0,60/0,65'ten 1,00'e çıktı. Bu sonucun nasıl okunması gerektiği ve eşik yöntemiyle
karşılaştırma [EVALUATION.md](EVALUATION.md) içinde tartışılır.

### Bilinen sınır: fan kaybı ve fan uyumsuzluğu

Bu iki sınıfta isabet v2'de yaklaşık %80–81'dir (v1: %76); hataların neredeyse
tamamı birbirine karışmadır. Vakaların bir kısmında fan komutu %100'e doymuş veya
hiç değişmiyor; bu durumda iki arıza aynı ölçümleri üretir ve pasif ölçümle
fiziksel olarak ayırt edilemez. Sistem bu vakalarda iki adayı da olasılıklarıyla
`uncertain` olarak raporlar; doğru arıza neredeyse her zaman ilk iki adaydadır.

Rapor bu durumda "Ne kontrol edilmeli?" listesinin başına ayırt edici testi
koyar: fan komutunu kısa süre değiştirmek (örneğin %60 → %80). Geri bildirim
komutla orantılı değişiyorsa fan kapasite kaybı, sabit kalıyorsa sürücü/geri
bildirim uyumsuzluğu daha olasıdır. Bağımsız bir hava
debisi/fan hızı ölçümü de ayrımı sağlar.

### Sentetik sonucun anlamı

Bu sayılar dijital ikizin ürettiği veridedir. Ölçüm gürültüsü ve kalibrasyon
hatası eklenmiş olsa da, gerçek ekipmanın ikizde olmayan davranışları
(gerçek fan eğrileri, nem dinamiği, kontrolör mantığı) ölçülmemiştir. Saha
doğruluğu, aşağıdaki yolla etiketli saha verisinde ölçülene kadar bilinmez.

## Sensörler bağlandığında: saha verisiyle yeniden eğitim

1. CSV dosyalarını mevcut dış veri sözleşmesiyle tanımlayın ([DATASET_INTAKE.md](DATASET_INTAKE.md)).
   Bölümler ekipman/zaman olarak ayrılır; sızıntı kontrolü otomatiktir.
2. Bakım kayıtlarından etiket dosyası hazırlayın. Her pencere bir bölüm, başlangıç,
   uzunluk (9–600 ölçüm), sınıf, etiketleyen ve iş emri referansı taşır.
   Pencereler çakışamaz.
3. Satırları üretin; nominal değerler ekipmanın plaka değerleridir:

   ```sh
   .venv/bin/canovatwin-site-rows site/manifest.json site/labels.json \
     --output .local/site-rows.jsonl --nominal-airflow 2.5 --nominal-cooling 10
   ```

   Kalite kapısından geçmeyen veya gerekli kanalı eksik pencere sessizce atılmaz;
   gerekçesiyle `rejected` listesinde döner.
4. İkiz ve saha verisiyle birlikte eğitin. Saha pencereleri eğitimde beş kat
   ağırlıklandırılır ve ayrıca raporlanır:

   ```sh
   uv sync --locked --extra train
   .venv/bin/canovatwin-train examples/training/twin-dataset-v2.json \
     --site-rows .local/site-rows.jsonl --output-dir .local/training/site-001 \
     --install --min-site-test-macro-f1 0.9
   ```

   `--min-site-test-macro-f1` kapısı, saha test pencerelerinde hedef tutturulmazsa
   kurulumu reddeder.
5. Yeni artefakt ve sabitlenmiş özet aynı değişiklikte gelir. `ENGINE_VERSION`
   artırılır, rapor `docs/training/` altına konur ve PR incelemesiyle birleştirilir.

## Sürüm ve geriye uyumluluk

Model değişimi bir motor değişimidir. Eski motorlarla kaydedilmiş analizler okunur ve
karşılaştırılır, fakat 0.6.0 motoru bunları "aynı sonuç" iddiasıyla yeniden
oynatmaz (`ReplayIncompatible`). Aynı girdi yeni motorla yeniden analiz edilebilir.

Kalitesi yetersiz pencereler artık B03'e uğrar ve yalnızca kanıtı olan veri
arızalarını aday gösterir: eksik ölçüm → sensör kaybı (F03), güncelliğini yitirmiş
akış → haberleşme kaybı (F08), ölçüm boşluğu → belirsiz haberleşme kaybı.

## Komutlar

```sh
.venv/bin/canovatwin-train examples/training/twin-dataset-v2.json --output-dir .local/training/run-001
.venv/bin/canovatwin-evaluate run examples/evaluation/synthetic-v2.json --split test --output-dir .local/evaluation/run-002
```

Eğitim çıktı klasörü: `dataset.jsonl`, `fault-signature-v2.json`, `report.json`,
`report.md`. Var olan klasörün üzerine yazılmaz. 24.000 pencerelik tam eğitim
bu makinede yaklaşık 10 dakika sürer (veri üretimi ~2 dakika).
