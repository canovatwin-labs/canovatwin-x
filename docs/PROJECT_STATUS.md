# CanovaTwin X — Güncel yetenek ve tamamlanma durumu

**10 Aralık 2026 · Uygulama 0.26.1 / Motor 0.12.0 · Öğrenilmiş arıza imzası ve dış inceleme düzeltmeleri geliştirme dalı**

Dış inceleme düzeltmeleri: model hatası artık analiz modelinin bilmediği tesise
karşı ölçülür (`dynamic-1.1`); komut satırının referans üreteci ve `dynamic-1.0` modelle aynı denklemi kullandığından bu kayıtlar "öz-tutarlılık, doğrulama değil" olarak etiketlenir; üretilen veriler
gelecek tarih taşımaz; arıza başlangıcı tahmin edilir ve grafikte işaretlenir;
rapor "ne oldu / olası neden / ne kontrol edilmeli" özetiyle başlar ve PDF olarak
kaydedilir; enerji göstergesi eklendi; tek komutla demo (`canovatwin-api demo`);
panel yalnızca çalışan 12 uzmanı Türkçe adlarıyla gösterir. Eşik yöntemiyle
karşılaştırmanın dürüst tartışması [EVALUATION.md](EVALUATION.md), tek sayfalık tez sonucu [THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) içindedir.

Çalışan çıktı: yerel panel, API ve CLI üzerinden kullanılan, kalıcı geçmiş ve
kanıtlı rapor üreten 12 uzmanlı çevrimdışı karar destek çekirdeği. Sprint 19 main üzerinde. Sprint 20 PR #48 ara dala birleştirildi; bu çalışma
onaylı değişikliği main tabanlı PR içinde korur. Geliştirme dalı ile main aynı
şey değildir.

Sprint 20, rapor → kanıt → üretici ajan → kaynak ölçüm incelemesini bağlar.
Arama, üretici filtresi, sayfalama ve adım süresi görünümü vardır. Analiz motoru,
veri şeması ve uzman sayısı değişmedi. [Kabul raporu](archive/sprints/SPRINT_20_REPORT.md).

## Ne kadarı tamamlandı?

- **Uzman uygulamaları: 12 / 36 (%33,3).** 24 rol planlıdır. Bu oran yalnızca
  uzman rol sayısının oranıdır; toplam ürünün veya iş yükünün tamamlanma oranı değildir.
- **Çevrimdışı inceleme zinciri çalışır:** senaryo/akış üretimi → doğrulama →
  analiz → kalıcı kayıt → rapor/kanıt inceleme → replay/koşum karşılaştırma.
- **Yedi mimari katmanın tamamında nihai kapsam bitmiş değildir.** L1/L5 sanal
  pilot; L2 temel kontrol; L3 çevrimdışı aktarım; L4 yerel kayıt; L6 12 uzmanlı
  çekirdek; L7 yerel operatör paneli seviyesindedir. Aşağıdaki katman envanteri
  tamamlanan parçaları ve açık sınırları birlikte gösterir.
- **Nihai ürün için açık ana işler:** bağımsız etiketli veriyle tanı doğrulaması,
  fiziksel model kalibrasyonu, sürekli ağ geçidi, sanal kontrolör durum makinesi,
  kalan 24 uzman ve grup koordinatörleri, değerlendirilmiş semantik bilgi erişimi,
  üretim işletimi/kişisel yetkilendirme ve Şubat 2027 sonrası saha kabulü.
- Toplam ürün için yüzde verilmez: özgün araştırma hedeflerinin süre/önem
  ağırlıkları ve saha kabul ölçümleri belirlenmiş değildir. Sprint sayısı bir
  toplam tamamlanma yüzdesine dönüştürülmez.

## Proje bugün neler yapabiliyor?

1. Tek termal bölge ve soğutma ünitesi için sıcaklık, nem, fan komutu/geri bildirimi, hava debisi, IT yükü ve soğutma kapasitesi üretir. Normal çalışma ve on arıza senaryosu vardır. Dinamik modelde sabit/dalgalı/toplu işlem iş yükleri, ayarlanabilir ortam ve yük, fan/soğutma/sensör gecikmeleri ve kademeli arızalar çalışır; önceki referans model korunur.
2. Eksik, eski, gelecek tarihli, aralık dışı veya tutarsız telemetriyi tespit eder. Eksik veriyi doldurmadan sensör ve akış sorunu olarak raporlar.
3. Zaman penceresinde sıcaklık eğimi, varyans, uygun durumda korelasyon ve ekipman oranlarını hesaplar; örnek kurallarla anormallikleri araştırır.
4. Destek ve karşı kanıtlarla neden adayları oluşturur. Eleştirmen zayıf adayları nihai listeden ayırır; belirsiz olanlar kesin teşhis olarak sunulmaz.
5. Aynı ekipmanın önceki, örtüşmeyen analizlerini belirtiler üzerinden eşler. Geçmiş adaylar doğrulanmamış olarak kalır.
6. Yerel dokümanlarda sözcük tabanlı arama yapar; alıntıyı doküman sürümü, hash ve karakter konumuyla gösterir. Üç demo notu hazırdır; kullanıcı kendi JSON notlarını verebilir.
7. Desteklenen adaylar için nominal kapasite sınırında what-if sıcaklık hesabı yapar; model hatasını MAE/RMSE ile, "sıcaklık sabit kalır" kıyas modeliyle birlikte ölçer. Yetersiz modelde sonuçları sınırlı örnek olarak işaretler.
8. Hesapları, kaynak bağlantılarını ve raporu kontrol eder. Bozuk uzman çıktısı veya doğrulama hatasında nihai raporu engeller.
9. Girdi, politika, sonuç, kanıt, ajan izi ve araştırma kaynaklarını SQLite'a kaydeder. Dinamik deneyin üretici sürümü, ayarları, tohumu ve başlangıcı uzman girdilerinden ayrı saklanır. Olay inceleme durumunu gerekçeli ve revizyon kontrollü yönetir.
10. Saklanan girdilerle yeniden analiz yapar; süreler dışındaki sonuç farklarını gösterir. Sonradan eklenen geçmiş/dokümanlar eski çalışmayı değiştirmez.
11. CLI üzerinden Türkçe metin veya JSON çıktı verir. `core6` ve `mvp12` profilleri seçilebilir. Sıfır LLM çağrısı ve sıfır fiziksel komutla çalışır.

12. Yerel HTTP üzerinden analiz, katalog, geçmiş, durum ve replay işlemlerini sunar. Okuma/yazma yetkileri, katı JSON doğrulaması, boyut sınırı, hata zarfı ve OpenAPI vardır.

13. Türkçe React panelinden senaryo üretir; olay, rapor, telemetri, kanıt, ajan izi ve geçmişi gösterir. Gerekçeli durum değişimi ve yeniden analiz API üzerinden kaydedilir. Okuma/yazma yetkisi sunucudan öğrenilir; anahtar yalnızca sekme belleğinde tutulur.

14. Sürümlü sentetik deney manifestiyle train/validation/test kümelerini ayırır; arıza başlangıcı, şiddeti, gürültü ve eksik sensör oranını değiştirir. Aynı 22 test vakasında eşik yöntemi, core6 ve mvp12 sonuçlarını JSON/CSV/Markdown olarak dışa aktarır. Alarm, aday, kapsama ve süre metrikleri hesaplar; deney çevrimdışıdır ve bağımsız saha doğrulaması değildir.

15. Dış CSV veri seti için kaynak/lisans beyanını, SHA-256 dosya bütünlüğünü, sensör sütunu ve birim eşlemesini, zaman sırasını, eksik/aralık dışı ölçümleri ve varlık/zaman ayrımlı deney kümelerini çevrimdışı doğrular. Raporlanan kaynak ve lisans henüz bağımsız doğrulanmış değildir; varsayılan doğrulama komutu teşhis çalıştırmaz.

16. Doğrulanmış dış CSV parçasından seçilen 3–600 ölçümü `declared_external` kökeniyle altı uzmanlı keşif analizine verir. Kanıtlar ve çalışma kipi dış veri olarak işaretlenir; etiketler bilinmiyor, insan incelemesi her sonuçta zorunludur. Doğrudan API'de dış kaynak iddiası reddedilir. Bu yol saha teşhis başarısı olarak puanlanmaz.

17. Çevrimdışı sentetik telemetri akışında ölçüm ve geliş zamanlarını ayrı tutar; sınırlı sıra bozulmasını düzenler, geç/çift kayıtları ve tampon dolmasını açıkça reddeder. Bağlantı ve tazelik durumunu ayrı raporlar, yalnızca sıralanmış ve kesinleştirilmiş ölçümlerden analiz penceresi oluşturur. Bu bellek içi toplayıcı tek başına ağ, PLC veya kalıcı kayıt içermez.

18. Ayrı SQLite olay günlüğüyle sentetik akışa yeniden açılış sonrası devam eder. Kabul edilen işlemler atomik kaydedilir; olay sırası ve hash zinciri okunurken doğrulanır. Bozuk kayıt, eşzamanlı yazar ve başarısız disk yazısı açıkça durdurulur. Bu, canlı bağlantı veya saldırgana dayanıklı imzalı denetim günlüğü değildir.

19. CC BY 4.0 lisanslı AAU sunucu odası Zenodo v5 kaydının iki küçük yardımcı CSV dosyasını çevrimdışı ve yayıncı checksum'larıyla doğrulayarak 1.521 gerçek eşzamanlı sıcaklık çiftini içe alır. Açık saat dilimi varsayımı ve zaman ayrımlı train/validation/test raporu üretir. İki kanal dışında ölçüm ve arıza etiketi olmadığından keşif incelemesi çekimser kalır; saha teşhis puanı oluşturulmaz.

20. Figshare v3 hastane AHU dosyasını yayıncı checksum'ıyla eşleyip makalenin satır, yıl ve etiket sayılarıyla karşılaştırır. Yıl farkı, yinelenen cihaz/saat anahtarları ve boş hücreleri raporlar. Bu kaynak denetimi tanı puanı üretmez.

21. Akış laboratuvarında aynı dinamik fiziksel senaryoyu düzenli aktarım, gecikme/tekrar veya bağlantı kesintisi altında çalıştırır. Sadece kabul edilen sıralı pencere analiz edilir; reçete, ret gerekçeleri, geliş/ölçüm saatleri ve tazelik izi SQLite kaydında korunur. Panel sonucu, grafiği, filtreli olay izini ve JSON indirmeyi sunar. Bu hızlandırılmış sanal saatli tekrar, canlı cihaz bağlantısı değildir.

22. Yapılandırılmış sentetik ekipmanları ve geçmişte gözlenen kimlikleri listeler. Seçilen ekipmanın olayları, son kayıtlı penceresi, sensör etiket/birim/kalite aralıkları ve eksik değerleri ayrı görünür. Senaryo ve aktarım deneyleri ekipman hedefiyle açılır; kayıtlar ve geçmiş vakalar ekipman bazında ayrılır. Tanımlar yerel ayardan yüklenir; web üzerinden katalog düzenleme yoktur.

23. Aynı ekipmanın iki farklı kayıtlı koşumunu API üzerinden karşılaştırır: 11 kanalda mevcut ölçüm istatistikleri, eksik sayıları, aday − temel farkları, aktarım sayaçları ve değişen girdi alanları görünür. Panelde kimlik girişi veya olay geçmişinden iki kayıt seçimi vardır; karşılaştırma yeni analiz veya geçmiş kaydı üretmez.

24. Kayıtlı rapordaki kanıt bağlantısını seçerek üreticiyi, kaynak ölçümleri ve
raporda destek/karşı kanıt olarak kullanımını inceler. Ajan adımları, kayıtlı
sıra/süre/durum ve tam ajan+görev kimliğiyle eşleşen çıktıları gösterir. Eksik
referanslar görünür; paralel çalışma veya nedensellik çıkarımı yapılmaz.

## Yedi katmanın durumu

### L1 — Fiziksel veya sanal cihaz: sanal pilot tamamlandı

Tek bölgeli indirgenmiş termal model, sensörler ve on arıza enjeksiyonu çalışıyor. Dinamik işletim modelinde reçete edilmiş yük/ortam değişimleri, ölçüm gürültüsü, sensör gecikmesi ve kademeli arıza davranışı var. Değerlendirme manifesti ayrıca arıza başlangıcı, şiddet, gürültü ve kayıp sensör oranını ayarlar. Gerçek cihaz, çoklu kabinet, ayrıntılı hava/nem/hidrolik modeli ve CFD yok. Bu katman fiziksel tesisle doğrulanmadı.

### L2 — Kontrol mantığı: temel simülasyon kontrolü var

Sıcaklığa bağlı deterministik oransal fan komutu, ayrı fan geri bildirimi ve arıza davranışı var. Dinamik modelde fan ve soğutma birinci dereceden gecikmeli tepki verir. Tam PLC durum makinesi, CODESYS/IEC 61131-3 programı, kontrol kodu testi ve güvenlik kontrolörü yok. Ajanlar bu kontrol çevrimine komut yazmıyor.

### L3 — Haberleşme: süreç içi/JSON sınırı var, endüstriyel bağlantı planlı

Türlü giriş sözleşmesi, zaman/kaynak kontrolü, JSON dosyası okuma ve yerel HTTP API çalışıyor. Dış CSV veri kümesi için ayrı, kaynak ve birim beyanlı doğrulama sınırı var; doğrulanmış sınırlı pencere çevrimdışı keşif analizine alınabilir. OPC UA, Modbus, gerçek gateway, kesintiden sonra ağ bağlantısı toparlama ve gerçek cihaz I/O eşlemesi uygulanmadı.

### L4 — Veri platformu: yerel kayıt ve kaynak snapshot'ları tamamlandı

SQLite, atomik kayıt, olay/çalışma ayrımı, kanıtlar, ajan izleri, revizyon, denetim geçmişi ve replay var. Yerel doküman ve geçmiş vaka snapshot'ları saklanıyor. PostgreSQL, pgvector, kurumsal kişisel hesap yönetimi, otomatik yedekleme ve üretim işletimi planlı.

### L5 — Dijital ikiz: pilot model, what-if ve tutarlılık denetimi tamamlandı

Enerji dengesi, sınırlı karşı olgusal projeksiyon, referans sıcaklık tahmini ve MAE/RMSE var. Varsayımsal parametreler kullanılıyor. Otomatik kalibrasyon, gerçek ekipman validasyonu ve geniş tesis modeli yok. Sentetik öz-tutarlılık gerçek tesis doğruluğu değildir.

### L6 — Çok ajanlı çekirdek: 12 uzmanlı çevrimdışı MVP tamamlandı

Global Supervisor, ortak fabrika, izinli araçlar, görev/araç/süre bütçeleri, iki profil ve F03/F04 doğrulama kapıları çalışıyor. Katalog 36; uygulanmış rol 12; kalan rol 24. Doğrulanmış dış veri penceresinde yalnızca mevcut core6 çalışır; kanıt kaynağı ve rapor sınırlamaları farklıdır. B03, dijital ikizle eğitilmiş imza sınıflandırıcısıyla aday sıralar; dağılım dışında kurallara döner. Grup koordinatörleri planlı. LangGraph, LLM adaptörü ve vektör RAG henüz eklenmedi. Süre sınırı işbirliklidir; güvenilmeyen harici kodu zorla sonlandıran süreç izolasyonu yok.

### L7 — Kullanıcı erişimi: CLI, API ve operasyon/deney paneli çalışıyor

Analiz, katalog, geçmiş, ayrıntı, durum değişikliği, denetim ve replay komutları var. FastAPI ile 21 HTTP yolu, okuma/yazma anahtarları ve yerel OpenAPI çalışır. Aynı servisten açılan React paneli, 11 senaryo, iki profil, olay filtresi/sayfalama, rapor, telemetri grafiği/tablosu, kanıtlar, ajan izi, durum yönetimi ve yeniden analizi sunar. Operasyon görünümünde gerçek kayıtla doldurulan tesis şeması, sayfaya ait sayaçlar ve sıcaklık/güç eğrileri vardır. Deney formu çalışma koşullarını düzenler; telemetri ekranı ayrıca fan grafiğini sunar. Çevrimdışı deney CLI'si üç yöntemi karşılaştırıp raporlar; veri seti CLI'si dış CSV dosyalarını doğrular ve isteğe bağlı sınırlı keşif incelemesi yapar. Panelde aynı ekipmanın iki kayıtlı koşumu karşılaştırılabilir. Yeni analiz sayfasının üstündeki CSV kartı tek bir dosyayı (en fazla 1 MB, virgül veya noktalı virgül, nokta veya virgül ondalık, ofsetsiz zamanlar için seçilen saat dilimi) aynı doğrulayıcıdan geçirip analiz eder; yalnız son 3–600 satır incelenir ve rapor bunu dosya adıyla yazar. Eksik kanallı dosyada ölçülen giriş sıcaklığındaki anormallik nedensiz bildirilir (motor 0.10.0). Ekipman kartları analiz ayarlarını gösterir; ekipman yalnız yapılandırmadan eklenir. Ayrı bir dış veri ekranı yoktur. Olay kapatılırken teknisyen geri bildirimi seçilir ve sayımı olay listesinde görünür; raporda kanal kapsamı listelenir. Eski ölçümler canlı olarak sunulmaz. Ayrı kapsamlı Agent Workbench, çoklu deney karşılaştırmalı Digital Twin Lab ve kişisel kullanıcı yönetimi henüz yoktur.

Akış laboratuvarı, L3'ün çevrimdışı aktarım deneyini L4'te kayıtlı reçete ve
L7'de operatör akışına bağlar. Toplam 18 HTTP yolu vardır. Varlık kataloğu ve ekipman bazlı geçmiş/deney akışı vardır. Gerçek gateway
ve arka planda sürekli oturum hâlâ uygulanmadı.

## 36 ajan rolünün tek tek durumu

Global Supervisor aşağıdaki 36 rolün dışındadır ve çalışır durumdadır. Planlı rolün adına benzer bir araç bulunması, o rolün uygulanmış olduğu anlamına gelmez.

### A — Sensör ve veri zekâsı

- **A01 Data Supervisor — Planlı.** Grup koordinatörü henüz yok.
- **A02 Sensor Validator — Çalışıyor.** Aralık, zaman, kimlik ve fiziksel tutarlılık kontrolü.
- **A03 Signal Analyzer — Çalışıyor.** Pencere istatistikleri, trend, varyans ve korelasyon.
- **A04 Drift Detector — Planlı.** Bağımsız kayma uzmanı yok; mevcut sensör farkı kuralı bunun tamamlandığı anlamına gelmez.
- **A05 Data Fusion — Planlı.** Çoklu ölçüm birleştirme uzmanı yok.
- **A06 Missing Data Analyst — Çalışıyor.** Sensör bazlı eksik değer ve akış boşluğu analizi.

### B — Arıza ve kök neden

- **B01 Fault Supervisor — Planlı.** Grup koordinatörü henüz yok.
- **B02 Anomaly Investigator — Çalışıyor.** Belirtilerin bağlamsal kural analizi.
- **B03 Root Cause Analyst — Çalışıyor.** Dijital ikiz verisiyle eğitilmiş imza sınıflandırıcısından olasılık sıralı adaylar; dağılım dışında kurallı adaylar ve destek/karşı kanıtlar; yetersiz veride kanıtlı veri arızaları. Ayrıntı: [LEARNING.md](LEARNING.md).
- **B04 Fault Correlator — Planlı.** Ayrı olay korelasyon uzmanı yok.
- **B05 Historical Case Matcher — Çalışıyor.** Sınırlı, zamansal olarak uygun geçmiş belirti eşleme.
- **B06 Hypothesis Critic — Çalışıyor.** Adayları eleştirme, zayıfları ayırma ve belirsizliği koruma.

### C — Bakım ve güvenilirlik

- **C01 Maintenance Supervisor — Planlı.**
- **C02 Maintenance Planner — Planlı.**
- **C03 Component Health Analyst — Planlı.**
- **C04 Failure Risk Analyst — Planlı.**
- **C05 Spare Parts Analyst — Planlı.**
- **C06 Maintenance History Analyst — Planlı.**

Bakım önerisi, ekipman sağlık puanı, risk tahmini ve parça planlaması bu sürümün tamamlanmış özellikleri değildir.

### D — Dijital ikiz ve simülasyon

- **D01 Twin Supervisor — Planlı.** Grup koordinatörü henüz yok.
- **D02 Simulation Designer — Çalışıyor.** Desteklenen adaylardan sınırlı what-if senaryoları oluşturup hesaplama.
- **D03 Thermal Analyst — Planlı.** Termal hesap aracı var; ayrı uzman rol henüz yok.
- **D04 Energy Analyst — Planlı.** Enerji verimliliği/PUE uzmanı yok.
- **D05 Parameter Calibration Agent — Planlı.** Otomatik kalibrasyon yok.
- **D06 Simulation Validator — Çalışıyor.** Referans ölçüme göre MAE/RMSE ve model yeterliliği kontrolü.

### E — PLC ve yazılım doğrulama

- **E01 PLC Supervisor — Planlı.**
- **E02 PLC Code Analyzer — Planlı.**
- **E03 Change Impact Analyst — Planlı.**
- **E04 Test Generator — Planlı.**
- **E05 Test Execution Agent — Planlı.**
- **E06 Regression Analyst — Planlı.**

Python testlerinin bulunması bu PLC uzmanlarının tamamlandığı anlamına gelmez. Gerçek kontrolör bağlantısı, kontrol kodu analizi ve PLC regresyon testi henüz yok.

### F — Bilgi ve raporlama

- **F01 Knowledge Supervisor — Planlı.** Grup koordinatörü henüz yok.
- **F02 Technical Document Retriever — Çalışıyor.** Yerel sözcük tabanlı, sürümlü kaynak erişimi; semantik RAG değil.
- **F03 Evidence Verifier — Çalışıyor.** Telemetri ve dondurulmuş kaynaklardan sonuçların yeniden hesaplanması/doğrulanması.
- **F04 Report Composer — Çalışıyor.** Doğrulanmış sonuç, kaynak, eleştiri ve model değerlendirmesiyle rapor.
- **F05 Operator Assistant — Planlı.** Doğal dil sohbet arayüzü yok.
- **F06 Recommendation Reviewer — Planlı.** Ayrı öneri/risk uzmanı yok.

## Tamamlanan sprint çıktıları

- Sprint 1: ilk altı uzman, katı sözleşmeler, sentetik veri ve güvenli çekirdek.
- Sprint 2: kalıcı kayıt, yaşam döngüsü, denetim ve tekrar çalıştırma.
- Sprint 3: diğer altı uzman, kaynak snapshot'ları, eleştiri, what-if ve model denetimi; altı/on iki rol profilleri.
- Sprint 4: yerel, kimliği doğrulanan API; yetki, sözleşme ve hata sınırları; gerçek HTTP doğrulaması.

- Sprint 5: aynı servisten açılan React paneli, bellek içi oturum, gerçek API ile operatör akışları; tarayıcı, arayüz ve paket doğrulaması. Yeni uzman eklenmedi.

- Sprint 6: üç dinamik iş yükü profili, gecikmeli ekipman/sensör tepkisi, kademeli arızalar ve kayıtlı deney koşulları; daha yoğun operasyon ekranı, tesis şeması ve üç telemetri grafiği. Ajan sayısı değişmedi.

- Sprint 7: seed ayrımlı sentetik manifest, değişken enjeksiyon, bağımsız eşik tabanı ile core6/mvp12 karşılaştırması, hata/kapsama/süre metrikleri ve tekrar üretilebilir çevrimdışı raporlar. Ajan sayısı değişmedi.

- Sprint 8: dış veri için çevrimdışı CSV doğrulama sözleşmesi, birim dönüşümü, veri kalitesi özeti, hash ve split sızıntı kontrolleri. Gerçek veri seti henüz seçilmedi ve teşhis motoruna bağlanmadı.

- Sprint 9: doğrulanmış dış CSV'den sınırlı keşif incelemesi, ayrı çalışma ve kanıt kökeni, bilinmeyen etiket ve zorunlu insan incelemesi. Gerçek veri seti ve saha puanı hâlâ yok.

- Sprint 10: sentetik telemetri için ölçüm/geliş zamanını ayıran sınırlı akış toplayıcısı, sıra bozulması, geç/çift veri, tampon dolması ve bağlantı/tazelik durumları. Canlı ağ ve PLC bağlantısı yok.

- Sprint 11: ayrı SQLite olay günlüğü, atomik yazma, hash zinciriyle bozulma kontrolü, yeniden açılışta deterministik akış kurtarma ve eşzamanlı yazar reddi. Canlı gateway yok.

- Sprint 12: lisansı ve sürümü kayıtlı bağımsız AAU sunucu odası sıcaklıklarını kaynak hash'leriyle içe alma, aynı anda ölçülmüş iki kanal ve zaman ayrımlı deney kümeleri; sınırlı keşif analizi ve açık yetersiz veri sonucu. Arıza etiketi ve saha teşhis puanı yok.

- Sprint 13: yayıncı sürümüne sabit hastane AHU kaynak denetimi; tarihin makaleyle uyuşmaması, çift kayıtlar ve boş ölçümler görünür. Bağımsız teşhis doğrulaması açık.

- Sprint 14: üç aktarım profili, katı olay izi ve pencere eşleşmesi, kalıcı deney metadatası, yeni API yolu, akış çalışma alanı ve JSON dışa aktarma. Ajan sayısı değişmedi.

- Sprint 15: sürümlü sentetik varlık/etiket kataloğu, ekipman bazlı geçmiş sayfalama, iki bağımsız sentetik hedef, eski kayıt uyumluluğu ve operatör inceleme alanı.

- Sprint 16: salt okunur, aynı ekipmanla sınırlı kayıtlı koşum karşılaştırma API'si. Yeni ajan veya panel ekranı eklenmedi.

- Sprint 17: kayıtlı koşumların panelde yan yana karşılaştırılması, olay geçmişinden seçim, eksik/veri farkları ve sürümlü JSON dışa aktarma.

- Sprint 18: ortak koyu tasarım, operasyon merkezi, ekipman görselleri ve etkileşimli telemetri grafikleri.

- Sprint 19: ekipman arşivinden koşum seçimi ve dört kanalda ortak ölçekli bağıl zaman eğrileri.

- Sprint 20: seçilebilir kanıt kaynakları, rapor bağlantıları, filtre/sayfalama, ajan süre/adım incelemesi ve kayda bağlı sekmeler arası geçiş. Uzman sayısı 12/36 kalır.

## Doğrulama ve sınırlar

Sprint 20: 632 Python / 82 panel testi; toplam satır+dal kapsamı %94,92. Kurulu paket/gerçek HTTP ve salt okunur tarayıcı akışı doğrulandı. Ayrıntı: [SPRINT_20_REPORT.md](archive/sprints/SPRINT_20_REPORT.md).

Sprint 17: 629 Python / 59 panel testi; toplam kapsam %94,95. Salt okunur tarayıcı akışı, geçmişten seçim, JSON indirme ve 375 piksel ekran doğrulandı. Ayrıntı: [SPRINT_17_REPORT.md](archive/sprints/SPRINT_17_REPORT.md).

Sprint 16: 629 Python / 50 panel testi geçti; toplam kapsam %94,95. Karşılaştırma modülü, okuma yetkisi, değişmeyen audit ve kurulu 0.16.0 paketin gerçek HTTP yolu doğrulandı. Yeni panel ekranı yoktur. Ayrıntı: [SPRINT_16_REPORT.md](archive/sprints/SPRINT_16_REPORT.md).


Sprint 15'te 618 Python testi ve 50 arayüz testi geçti; kod/biçim, TypeScript ve Vite 8 üretim derlemesi temiz. Python toplam satır+dal kapsamı %94,86; bu oran bilimsel teşhis başarısı değildir. 11 fiziksel senaryo × 3 aktarım profili, sınır örnek sayıları, bozuk iz, yetki, kayıt sonrası uygulamayı yeniden açma ve yeniden analiz sınandı. Tam npm audit sıfır bulgu verdi. Önceki 11 senaryo × 3 iş yükü profili testleri korunuyor.

Sprint 15'te temiz ortamda kurulu 0.15.0 paketi ve gerçek HTTP üzerinden 22 referans + 33 dinamik birleşim ve üç aktarım profili, kimlik/yetki, kalıcı kayıt, durum, replay, sürüm/şema, panel varlıkları ve dört eşzamanlı yazma doğrulandı. Aynı kurulu pakette 66 yöntem/vaka değerlendirmesi tamamlandı; Sprint 7'nin süreler dışındaki sonuç hash'i değişmedi. Dış veri CLI'si üç parçalı yerel test dosyasında içe alma ve keşif incelemesi yaptı. Önceki sprintin kayıtları yeni deney metadatası olmadan okunup yeniden analiz edilebilir. WebKit'te Sprint 6 kapsamında dinamik ayarlarla deney, iletişim eskimesi uyarısı, üç grafik, replay, oturum temizliği ve dar/yatay/geniş ekran akışları kontrol edildi. Sprint 9 yeni panel akışı eklemedi.

Henüz yapılmayanlar: çok kanallı ve arıza etiketli bağımsız HVAC veri kümesiyle teşhis doğrulaması, LLM/klasik ML baseline karşılaştırması, bağımsız veri üzerinde Macro-F1/Top-3 doğruluk, bilimsel güven aralıkları, gerçek şirket verisi ve donanım validasyonu. AAU veri kümesinin saat dilimi varsayımı yayıncı tarafından doğrulanmış değildir. Tüm ajanlar deterministik araç kullanır; B03 adayları dijital ikiz verisiyle eğitilmiş, sabit sürümlü bir imza sınıflandırıcısından gelir ([LEARNING.md](LEARNING.md)). Saha verisinde doğruluğu henüz ölçülmedi; LLM çağrısı yoktur.

Üretim emniyet sistemi, tam kurumsal ürün veya gerçek tesis dijital ikizi doğruluğu iddiası yoktur. Şubat 2027 sonrası şirketin izin verdiği donanıma salt okunur adaptör eklemek ileri kapsamdır.

## GitHub kalite kapısı — 30 Ekim

Public/MIT organizasyon deposu, ayrı hesaplarla katkı ve inceleme düzeni kuruldu.
Python 3.12 sözleşme farkı giderildi; üç Python sürümünde Linux CI doğrulandı.
Ana dalda üç kalite kontrolü zorunlu; mevcut yönetici istisnası korunuyor.
Ayrıntılar ve sınırlar [GitHub devir raporunda](archive/reports/GITHUB_HANDOFF_REPORT.md).
Bu altyapı adımı yeni uzman veya saha yeteneği eklemedi.

## Sıradaki mimari dilim

[On bileşenli ajan evrim planı](AGENT_EVOLUTION.md), gerçek uygulama durumunu,
güven sınırlarını ve kabul kapılarını tanımlar. Kanıt ayrıntısında seçili kaynak
ölçümleri sıcaklık/yük/fan grafiğinde işaretlenir. Yeni model doğruluğu iddiası yoktur.
