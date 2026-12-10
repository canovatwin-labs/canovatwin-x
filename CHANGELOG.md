# Changelog

## 0.27.0 — Sistem denetimi: kalan küçük bulgular (motor 0.13.0)

10 Aralık sistem denetiminin 9., 10., 11. ve 12. bulguları. Model ve kayıt biçimi
değişmedi; motor 0.12.0 kayıtları yeni sınır kapalı olarak birebir yeniden oynatılır.
9, 10 ve 11 önce API'de yeniden üretildi; 12 üretilemedi ve kodu değişmedi.

- **Senaryo tohumu (bulgu 9).** Senaryo ucunda `seed` sınırsızdı: 2^53 + 1 kayıtta doğru
  saklanıyor, panelde (JavaScript sayısı) 2^53 okunuyordu. Artık akıştaki gibi
  ±(2^53 − 1); dışındaki değer 422 `INVALID_REQUEST` ve `seed` alanını gösterir, kayıt
  oluşmaz. 2^53 − 1 kabul edilir.
- **Dosya adındaki yön karakterleri (bulgu 10).** "x", U+202E ve "gpj.csv"den oluşan ad
  saklanıyor ve ekranda "xvsc.jpg" gibi görünüyordu. Yön denetim karakterleri (U+061C,
  U+200E, U+200F, U+202A–U+202E, U+2066–U+2069) artık atılır; geriye bir şey kalmazsa ad
  saklanmaz. HTML olduğu gibi kalır; React onu metin olarak gösterir.
- **Uzun pencerede sakin sonuç (bulgu 11, motor 0.13.0).** Saatte bir satırlık 600
  satırlık dosya (25 gün) tek pencere olarak analiz ediliyordu; artış kuralı ilk ve son
  üçte biri (yaklaşık 8 gün) karşılaştırdığı için son gündeki 3 °C'lik ısınma 20
  pencerenin 20'sinde "belirti yok" aldı. 12 saatten uzun pencere artık ne "belirti yok"
  ne de "arıza bulunmadı" alır; durum "veri yetersiz", gözlem `CALM_WINDOW_TOO_LONG`
  ("Pencere çok uzun") olur ve sonraki adım daha kısa bir dönem ister. Anormallik yine
  bildirilir (son 8 günde +3 °C: iki motorda 20/20 "inceleme gerekli"). Kısa artışı bulmaz,
  yalnız sakin sonucu geri çeker. Sınır içinde de seyrelme kalır: 10 saatlik dakikalık
  pencerenin son saatindeki 3 °C artış iki motorda da 20/20 "belirti yok" aldı (tezde
  sınır olarak yazıldı). Halka açık bina verisinin 62 günü (10 saatten kısa) ve 22 vakalık
  değerlendirmenin 66 satırı 0.12.0 ile aynı çıktı.
- **Süre bütçesi (bulgu 12).** Kod değişmedi. 600 örneklik 66 analizde en yavaşı 25,9 ms
  sürdü (bütçe 5 s). Bütçe aşılırsa rapor yerine `DEADLINE_EXCEEDED` engeli döner; bu
  SECURITY.md ve tezde yazıldı. Yavaş bir makinede denenmedi.
- **Panel.** "Pencere çok uzun" etiketi; CSV yükleme notu 12 saat sınırını yazar.

## 0.26.2 — Sistem denetimi: tez ve README metni (motor 0.12.0)

10 Aralık sistem denetiminin 6., 7., 13. ve 14. bulguları. Yalnız metin değişti; kod,
motor, model ve kayıt biçimi aynı.

- **Alarm iddiası (bulgu 6).** Tezin "akış, sentetik ikizde alarmı kaçırmaz" cümlesi
  ölçümle çelişiyordu. Yerine sayılar yazıldı: 22 vakada 20/20, 4.000 pencerelik testte
  arızalı 3.546 pencerenin 3.512'si (%99,0), 11 kanal. "Hiçbir arızayı kaçırmaz"
  savunulamaz iddialara eklendi (34 pencere alarmsız; 0,5 °C sapma 0/20; dört kanalda
  küçük soğutma kaybı 0/20).
- **README sınırları (bulgu 7).** "11 kanal yoksa yalnız veri kalitesi teşhis edilir"
  cümlesi motor 0.10.0'dan beri yanlıştı. README artık nedensiz anormalliği, otomatik
  kapanan "ölçülen kanallarda belirti yok" sonucunu ve koşullarını, en önemli sınırı da
  yazar: halka açık bina verisinde 44 arızalı günün 35'i bu sonucu aldı. Donma kontrolü
  satırı motor 0.12.0'a göre güncellendi.
- **Roller (bulgu 13).** Tez girişi "çok uzmanlı" diyordu. Artık rollerin deterministik
  kural ve tek bir sınıflandırıcı olduğunu, dil modeli olmadığını ve eleştirmenin sırayı
  değiştirmediğini yazar. Ölçüldü: 22 vakada eleştirmen 22 adayın hepsini korudu,
  hiçbirini çıkarmadı.
- **Kalibrasyon (bulgu 14).** "Kalibre edilmedi" yanına sentetik testteki kalibrasyon
  hatası yazıldı (ECE 0,005, 10 aralık); sahada ölçülmediği ve ayrı bir kalibrasyon
  adımı olmadığı belirtildi.
- LEARNING.md'deki iki başlıklı bozuk tablo düzeltildi.

## 0.26.1 — Sistem denetimi: API sınırları (motor 0.12.0)

10 Aralık sistem denetiminin 4., 5. ve 8. bulguları. Motor, model ve kayıt biçimi
değişmedi. Üçü de önce API'de yeniden üretildi.

- **Takvimin ucundaki başlangıç (bulgu 4).** Senaryo ve akış uçlarında `start`
  9999-12-31T23:59Z ya da 0001-01-01Z ise `OverflowError` oluşuyor ve 500
  `INTERNAL_ERROR` dönüyordu (senaryo yalnız ileri uçta, akış iki uçta). `start` artık
  2000–2099 yılları (UTC) arasında olmalı; dışındaki değer 422 `INVALID_REQUEST` ve
  `start` alanını gösterir, kayıt oluşmaz. İki uçta da 600 örneklik pencere çalışır.
- **İleri tarihli CSV (bulgu 5).** 2099 tarihli dosya saha kaydı olarak saklanıyordu;
  yüklemede analiz zamanı son satır olduğu için tazelik kontrolü işlemiyordu. Son satırı
  sunucu saatinden 5 dakikadan fazla ileride olan dosya artık 422 `CSV_REJECTED` ve
  Türkçe mesajla reddedilir ("yılı ve saat dilimini kontrol edin"); kayıt oluşmaz. Satırlar
  kesin artan zamanlı olduğu için bu bütün dosyayı kapsar. İstanbul saatini UTC diye
  okutan dosya (3 saat ileri) da reddedilir. 5 dakika saat kaymasına pay bırakır; en
  küçük saat dilimi farkı 15 dakikadır.
- **Sentetik üniteye CSV (bulgu 8).** API, `synthetic-unit-01`'e CSV kabul ediyordu; saha
  verisi sentetik ünitenin geçmişine karışıyordu (panel bunu zaten engelliyordu). Artık
  422 `CSV_REJECTED`: "… sentetik bir ünite; CSV yalnız saha ekipmanına yüklenebilir"
  ve saha ekipmanlarının adı.
- **Panel.** CSV yükleme notu ileri tarih kuralını yazar.

## 0.26.0 — Sistem denetimi: sakin sonucun koşulları (motor 0.12.0)

10 Aralık sistem denetiminin 2. ve 3. bulguları. Model ve kayıt biçimi değişmedi; motor
0.11.0 kayıtları yeni kurallar kapalı olarak birebir yeniden oynatılır.

- **Önce yeniden üretildi.** Dört kanallı dosyada (varsayılan normal pencere, tohum
  0–19) motor 0.11.0 şunların hepsine "ölçülen kanallarda belirti yok" verip olayı
  kapattı: giriş 30. örnekten sonra donmuş, giriş yaklaşık −5 °C, besleme = dönüş, ilk 3
  satır, ilk 30 satır (20/20 her biri). 11 kanallı tam pencere 3 satırda da "arıza
  bulunmadı" alıyordu.
- **Donmuş giriş (bulgu 2).** Referans sensörü olmayan kaynakta giriş, besleme havası
  değişirken 60 s aynı kalırsa `QUALITY_INLET_UNCHANGED_S`, besleme ölçülmüyorsa bütün
  pencerede tek değer gösterirse `QUALITY_INLET_CONSTANT_S` verilir ("veri yetersiz").
  Karşılaştırma için dönüş havası değil besleme kullanılır: dönüşe karşı kontrol LBNL'de
  13 arızasız günün 10'unu yanlış işaretlerdi.
- **Olağan dışı değerler (bulgu 2).** Eksik kanallı kaynakta giriş 5 °C'nin altına inerse
  `MEASURED_LOW_TEMPERATURE`, dönüş ile besleme arasındaki fark ortalama 1 °C'nin altında
  kalırsa `MEASURED_LOW_AIR_DELTA` verilir ("inceleme gerekli", neden adayı yok). Temiz
  dosyanın "belirti yok" metni artık dönüş–besleme farkını da yazar.
- **Kısa pencere (bulgu 3).** 60 s'den kısa ya da 30 örnekten az pencere ne "belirti yok"
  ne "arıza bulunmadı" alır; durum "veri yetersiz", gözlem `CALM_WINDOW_TOO_SHORT`.
  Anormallik kısa pencerede de bildirilir. Not yalnız sakin sonucun mümkün olduğu
  pencereye eklenir.
- **Ölçüm.** Aynı yedi dosya motor 0.12.0'da: değiştirilmemiş ve 61 satırlık dosya 20/20
  "belirti yok"; diğer beşi 0/20. LBNL'nin 62 günü, 22 vakalık değerlendirmenin 66
  yöntem/vaka satırı ve `review_conditions.py`'nin diğer bütün ölçümleri 0.11.0 ile
  aynıdır. Yeni ölçüm: `scripts/experiments/review_conditions.py calm`.
- **Kalan.** BT yükü sabit 0 kW olan dosya, giriş değişiyorsa hâlâ "belirti yok" alır.
  Tam 11 kanallı pencereye düşük giriş ve fark kuralı eklenmedi.
- **Panel.** Yeni gözlemlerin başlıkları ve "Ne oldu?" cümleleri Türkçe; CSV yükleme notu
  koşulları yazar. Politikada beş yeni alan var; olay kimliğine girmezler.

## 0.25.2 — Sistem denetimi: otomatik kapanan olay yeniden açılır (motor 0.11.0)

10 Aralık sistem denetiminin 1. bulgusu. Motor, model ve kayıt biçimi değişmedi.

- **Bulgu gizlenmesin.** Sensör çözünürlüğü ve kapasite kullanımı gibi ayarlar olay
  kimliğine girmez. Aynı pencere bu ayar değiştikten sonra yeniden analiz edilince aynı
  olaya eklenir. Olay ilk sonuçta otomatik kapandıysa, ikinci sonuç bir bulgu taşısa bile
  kapalı kalıyor ve kuyruğa girmiyordu. Önce yeniden üretildi: toplu iş yükü (6 kW),
  giriş sensörü 30. örnekten sonra donmuş, 20 tohumun 20'sinde bulgu gizlendi.
- **Düzeltme.** Servisin kapattığı (kişinin kapatmadığı) olaya yeniden oynatma olmayan
  ve bakılması gereken bir sonuç gelirse olay kendiliğinden açılır. Denetim izine aynı
  analizle `closed → open` ve "otomatik yeniden açıldı" gerekçesi yazılır. Kişinin
  kapattığı olay kapalı kalır; yeniden oynatma durumu değiştirmez. Aynı deneyde 20/20
  olay açıldı ve kuyruğa girdi. Eski bir veritabanında bu yolla gizlenmiş olaylar geçişle
  açılmaz; aynı pencerenin bir sonraki analizi onları açar.
- **Panel.** Denetim izinde yeni gerekçe Türkçe gösterilir; CSV yükleme notu bunu yazar.

## 0.25.1 — Nihai alıcı değerlendirmesi: saha ekipmanı etiketi (motor 0.11.0)

Alıcının nihai değerlendirmesinden yalnız etiket rötuşu koda geçti; motor, model ve kayıt
biçimi değişmedi. Kod bu sürümde donduruldu.

- **Saha ekipmanı etiketi (A1).** "Saha verisi (yüklenen)" ekipmanı Operasyon merkezinde
  "SANAL ÜNİTE", Ekipmanlar sayfasında "YAPILANDIRILMIŞ / SENTETİK" etiketiyle
  görünüyordu. İki ekranda da artık "SAHA VERİSİ" yazar. Operasyon merkezinin notu sanal
  ünite kartlarını saha verisi kartından ayırır.
- **Kısmi kapsam kararı (B).** Kısmi kapsamlı temiz sonuçlar otomatik kapanmaya devam eder
  (alıcının a seçeneği). Bedeli tezde karar olarak yazıldı: "belirti yok" arıza yok demek
  değildir; LBNL'de 44 arızalı günün 35'i bu sonucu aldı. Ekipman başına "kör nokta"
  sayacı (b seçeneği) gelecek çalışmadır.
- **Tez.** Bölüm 6'ya kararın gerekçesi ve fan karışmasının tohum 0–19 sayıları (zor
  koşulda 16/20, geç başlangıçta 20/20); bölüm 7'ye kör nokta sayacı ve kaba çözünürlükte
  ve kapasite sınırında normal işletimdeki uyarı sayısının azaltılması; bölüm 8'in pilot
  ölçütlerine "kısmi kapsamda kaçırılan arıza sayısı ayrıca raporlanır".

## 0.25.0 — Alıcı turu 3: inceleme kuyruğu, kısmi kapsamda belirti yok, saha ekipmanı (motor 0.11.0)

Her madde önce eski davranışla yeniden üretildi. Sınıflandırıcı yeniden eğitilmedi. Kod
bu turdan sonra donduruldu; kalan öneriler [THESIS_CONCLUSION.md](docs/THESIS_CONCLUSION.md)
bölüm 6, 7 ve 8'de sınır, gelecek çalışma ve ürünleşme maddesi olarak yazıldı.

- **İnceleme kuyruğu (A1).** Belirti bulunmayan sonuç (arıza bulunmadı ya da kısmi
  kapsamda belirti yok) yine olay olarak kaydedilir ama kapalı açılır; denetim izi bunu
  "otomatik kapatıldı" diye yazar. İnceleme gerekli, veri yetersiz ve tamamlanmayan
  analizler açık açılır. Sonraki analizler ve yeniden oynatma durumu değiştirmez; bu
  sürümden önce açılmış olaylar kendiliğinden kapanmaz. `GET /api/v1/incidents?pending=true`
  yalnız açık ve incelenen olayları listeler; panelin olay listesi bununla açılır. Olay
  özeti `auto_closed` ve `latest_observation_codes` taşır. Teknisyen geri bildiriminde
  otomatik kapananlar `auto_closed` olarak ayrı sayılır; `closed` artık yalnız bir kişinin
  kapattıklarıdır. Demoda kuyrukta 5 değil 3 olay kalır.
- **Motor 0.11.0 — kısmi kapsamda belirti yok (A2).** 11 kanalın hepsi olmayan bir
  kaynakta ölçülen kanallarda anormallik yoksa rapor "veri yetersiz" kalır ama
  `PARTIAL_CLEAR` gözlemini taşır: "Ölçülen kanallarda belirti yok", giriş sıcaklığının
  değişimi, en yüksek değeri ve eşikler. Panel bunu sarı "Veri yetersiz" yerine gri
  "Belirti yok (kısmi kapsam)" gösterir ve otomatik kapatır. Rapor sınırı her seferinde
  yazar: belirti olmaması ölçülmeyen taraftaki arızayı dışlamaz, küçük arızalar eşiğe
  ulaşmayabilir. Bedeli ölçüldü: dört kanallı dosyada haberleşme kaybı ve kontrol
  salınımı 20/20, şiddeti 0,4 ve altındaki soğutma kaybı 20/20, 0,5'te 5/20 bu sonucu
  alır (11 kanalda hepsi 20/20 "inceleme gerekli"); LBNL vekil eşlemede 44 arızalı günün
  35'i ve 18 arızasız günün 18'i. 22 vakalık değerlendirmenin 66 satırı, diğer inceleme
  ölçümleri ve LBNL skorları 0.10.0 ile aynı. Motor 0.10.0 ve öncesinin kayıtları kural
  kapalı birebir yeniden oynatılır (dört kanallı normal bir gerçek 0.10.0 kaydıyla test
  edildi).
- **Ölçülen yükle açıklama (A3).** Eksik kanallı dosyada IT yükü ölçülüyorsa "Ne oldu?"
  ısınmayı yükle ilişkilendirir: yük pencere içinde arttıysa "artış yük artışıyla
  uyumlu", kapasiteye yakınsa yük oranı; başka bir nedenin dışlanamadığını da yazar. Olası
  neden "Yük artışıyla uyumlu · arıza adayı değil" olur. Yalnız panel ifadesi; rapor
  durumu değişmedi.
- **Liste raporla aynı dili konuşur (A4).** Eksik kanallı dosyada olay listesi ve
  operasyon merkezi "Destekli aday yok" yerine "Neden belirlenemedi (kısmi kapsam)",
  "Yük artışıyla uyumlu" ya da "Belirti yok (kısmi kapsam)" yazar.
- **Saha ekipmanı (A5).** Varsayılan katalogda modeli olmayan "Saha verisi (yüklenen)"
  (`site-upload-01`, `source: "site"`) var. CSV yüklemesinin varsayılan hedefi odur ve
  tanımsız ekipmana yükleme reddedilir; sentetik senaryo ve akış deneyi saha ekipmanına
  kaydedilmez. Yeni analiz sayfasında yükleme ve senaryo ayrı ekipman seçer.
- **Tez.** Bölüm 3'e kısmi kapsamda belirti yok, kuyruk ve eksik kanalda küçük arıza
  ölçümü (B6); bölüm 4'e LBNL 0.11.0; bölüm 5 ve 6'ya sınırlar (simülasyonla eğitim, LBNL
  11 kanalın 3–5'i ve 10 sınıfın 2'si, fan "Orta" sınırı, 0,5 °C sapma, iki sensörlü
  donma, kalibre edilmemiş olasılıklar); bölüm 7'ye panelden ekipman ve ayar, bütün
  dosyanın zaman çizelgesiyle taranması, tek adımda "Kapat ve geri bildirim ver"; bölüm
  8'e kurumsal giriş ve roller, haftalık rapor ve sağlık puanı, "3 ayda 40 uyarı, 28'i
  doğru" biçiminde doğruluk raporu ve alıcının pilot ölçütleri (ölçülmedi).
- **LBNL betiği.** `report.json` yöntem başına `observation_days`, `days.csv` her gün
  için `observations` sütunu taşır.

## 0.24.0 — Alıcı turu 2: eksik kanalda anormallik, fan güven sınırı, Türkçe CSV (motor 0.10.0)

Her madde önce eski davranışla yeniden üretildi. Sınıflandırıcı yeniden eğitilmedi.
Ölçümler [THESIS_CONCLUSION.md](docs/THESIS_CONCLUSION.md) bölüm 2, 3 ve 4'te; ürünleşme
ve gelecek çalışma bölüm 7 ve 8'de.

- **Motor 0.10.0 — eksik kanalda nedensiz anormallik.** 11 kanalın hepsi olmayan bir
  kaynakta (ör. giriş, dönüş, besleme sıcaklığı ve BT yükü) giriş sıcaklığı ilk üçte
  birden son üçte bire en az 1 °C yükseldiyse ya da 27 °C'ye ulaştıysa rapor "veri
  yetersiz" yerine "inceleme gerekli" olur, artışı sayıyla yazar ve nedenin
  belirlenemediğini söyler; neden adayı üretmez. Kontroller duruma göre: sıcaklığı yerinde
  doğrulamak, ölçülmeyen tarafı kontrol etmek, eksik kanalları dışa aktarmak. Dört kanallı
  dosyada varsayılan koşulda normal pencere 0/20, yedi arıza senaryosu 20/20 "inceleme
  gerekli"; zor koşulda normal pencere 11 kanallı motorun uyardığı pencerelerde ve yalnız
  onlarda uyarır (360 örnekte 20/20, 600 örnekte 13/20). Teşhis değildir; arızalar
  birbirinden ayrılmaz. LBNL vekil eşlemede 44 arızalı günün 1'i, 18 arızasız günün 0'ı.
  22 vakalık değerlendirmenin 66 satırı ve diğer inceleme ölçümleri 0.9.0 ile aynı.
  Motor 0.9.0 ve öncesinin kayıtları kural kapalı birebir yeniden oynatılır (dört
  kanallı gerçek bir 0.9.0 kaydıyla test edildi).
- **Fan güven sınırı.** Fan komutu/geri bildirim uyumsuzluğu her zaman, fan performans
  kaybı da uyumsuzlukla birlikte ilk ikideyse en fazla "Orta" gösterilir. Alıcının
  önerdiği kural ("iki fan sınıfı ilk ikideyse") ölçülen çalışmaların hiçbirinde bandı
  değiştirmedi; yanıltıcı "Yüksek" zor koşulda geç başlayan 20 fan kaybının 14'ünde
  uyumsuzluk tek başına öndeyken çıkıyordu. Bedeli: doğru uyumsuzluk teşhisleri de "Orta"
  görünür. Yalnız panel; model ve kayıtlar değişmedi.
- **Türkçe CSV.** Noktalı virgül ayırıcı ve virgül ondalık (`delimiter`, `decimal`);
  panel ilk satırdan tahmin eder. Ofseti olmayan zaman damgaları seçilen saat diliminde
  okunur (`timezone`; ekipman tanımında `timezone`, yoksa panel Europe/Istanbul önerir).
  °C seçili bir sıcaklık sütunu °F gibi görünüyorsa dosya "°F olabilir" iletisiyle
  reddedilir. Noktalı virgüllü dosya virgülle gönderilirse ileti bunu söyler.
- **Ekipman ayarları ekranda.** Ekipman kartı soğutma kapasitesini, sıcaklık
  çözünürlüğünü ve saat dilimini; ekipman sayfası bütün analiz ayarlarını, her değerin
  tesis ayarı mı motor varsayılanı mı olduğunu belirterek gösterir. Ekipman panelden
  eklenemez; bunu açıkça yazar.
- **CSV kartı en üstte.** Yeni analiz sayfası: ekipman ve ayarları, CSV kartı, sentetik
  senaryo. Olay listesi dosya adını gösterir (`latest_source_name`); kayıt `upload`
  alanında dosya adını, satır sayılarını, ayırıcıları ve saat dilimini saklar.
- **"Yalnız son 600 satır" uyarısı.** Kart yüklemeden önce, rapor özeti en üstte
  "dosyadaki N satırdan yalnız son M satır incelendi" der. Dosyanın tamamını pencere
  pencere taramak gelecek çalışmadır.
- **Tez.** Bölüm 7'ye kanal sayısına göre kademeli teşhis, bütün dosyanın taranması ve
  alıcının panel önerileri; bölüm 8'e BACnet/Modbus/OPC UA, Teams ve ServiceNow/Jira,
  PostgreSQL/TimescaleDB, Docker ve veri gelmeme uyarısı, yönetici özeti ve geri
  bildirimden doğruluk raporu (10 madde); pilot ölçütleri alıcının ikinci önerisiyle (3
  ay, 10 ünite, kendi BMS dışa aktarımı; ölçülmedi).

## 0.23.1 — Güvenlik taraması düzeltmeleri (motor 0.9.0)

Bağımlılık taraması, statik tarama, git geçmişi taraması ve geçici bir yerel API'ye karşı
34 canlı deneme yapıldı; sonuçlar [SECURITY.md](SECURITY.md) içinde. Analiz, model ve
kayıt biçimi değişmedi.

- **Çok büyük `offset`.** SQLite'ın 64 bit sınırını aşan bir `offset` sürücüde taşıyor ve
  500 dönüyordu. Sayfalama artık 0–1.000.000.000 aralığını kabul eder; dışı 422.
  Komut satırı aynı sınırı kullanır.
- **Yabancı `Host` başlığı.** `canovatwin-api serve` ve `demo`, `Host` başlığı
  `127.0.0.1` veya `localhost` olmayan istekleri `400 INVALID_HOST` ile reddeder (DNS
  rebinding). Sunucu yanıtlarında `uvicorn` adı artık yazmaz.
- **Veritabanı izni.** Yeni geçmiş veritabanı `0644` yerine `0600` ile oluşur. Var olan
  dosyaların izni değiştirilmez.
- **Belgeler.** SECURITY.md 0.7.x yerine 0.23.x kapsamını, API korumalarını ve bu
  denetimi anlatır. Arşivdeki ilk sprint raporundan yerel klasör yolu kaldırıldı; yol git
  geçmişinde durmaya devam eder.

## 0.23.0 — Alıcı turu: güven düzeyi, tesis ayarları, kanal kapsamı, geri bildirim, CSV yükleme (motor 0.9.0)

Her madde önce eski davranışla yeniden üretildi. Sınıflandırıcı yeniden eğitilmedi.
Ölçümler [THESIS_CONCLUSION.md](docs/THESIS_CONCLUSION.md) bölüm 2, 3, 4 ve 8'de.

- **Güven düzeyi.** Panel "> %99" yerine Yüksek (≥ 0,80), Orta (0,50–0,80) veya Düşük
  (< 0,50) güven yazar. Sayı "Sayısal değer" açılır ayrıntısında, "kalibre edilmedi"
  notuyla durur; PDF'te açılır. Kayıtlı motor metni değişmedi. Fan demosunun PDF'i 4
  sayfadan 5 sayfaya çıktı; sıcaklık grafiği uzayan özet yüzünden ikinci sayfaya geçti
  ([demo.md](docs/demo.md), başsız Chrome ile ölçüldü).
- **Motor 0.9.0 — tesis başına ayar.** Ekipman yapılandırmasındaki isteğe bağlı
  `analysis` bloğu soğutma kapasitesini (varsayılan 10 kW), hava debisini, sensör
  çözünürlüğünü ve temel eşikleri okur. Blok yoksa analiz aynıdır. Giriş 1 °C, referans
  0,1 °C çözünürlükte 120 normal pencerede veriden çıkan ölçüm adımı 26 yanlış donma
  alarmı verdi; bildirilen 1 °C çözünürlükle 0. Bedeli: o çözünürlükte gerçek donma bu
  pencerelerde yakalanmadı. Motor 0.8.0 kayıtları çözünürlük ayarı kapalı birebir
  yeniden oynatılır (gerçek bir 0.8.0 kaydıyla test edildi); 22 vakalık değerlendirmenin
  66 satırı 0.8.0 ile aynı.
- **Kanal kapsama raporu.** Penceredeki ölçülen kanallara göre teşhis edilebilen ve
  edilemeyen arıza sınıfları, gerekçesiyle: panelde raporda, komut satırı metin
  çıktısında, `GET /api/v1/runs/{id}/coverage` ve LBNL deneyinin `report.json`
  dosyasında. LBNL'de 3–5/11 kanal ölçülüyor; yalnız F03 ve F08 teşhis edilebilir.
- **Teknisyen geri bildirimi.** Olay kapatılırken doğru teşhis / yanlış alarm / başka
  neden / bilinmiyor seçimi zorunlu (panel, API `outcome`, CLI `--outcome`). Denetim
  izine yazılır; olay listesinde sayım kartı; `GET /api/v1/feedback`. Analiz sonucu,
  politika ve replay değişmez. SQLite şeması 2: şema 1 dosyası ilk yazma açılışında
  yerinde yükseltilir, salt okunur açılış yükseltmez.
- **Panelden CSV yükleme.** Yeni analiz sayfasında kart; `canovatwin-dataset`
  doğrulayıcısı, Türkçe hata ve dosya satır numarası, sınırlar ekranda, kanal ve birim
  eşlemesi seçim listesiyle. En fazla 1 MB, son 3–600 satır. `POST /api/v1/analyses/csv`.
- **Fan adım testi ölçüldü.** Dijital ikizde komut 60 s boyunca 30 puan düşürüldü; 20
  tohum, normal ve zor koşul, şiddet 1,0 ve 0,5. Orantılı okuma 160/160 ayırdı; yalnız
  "izliyor mu" okuması yarı şiddette 40/80 yanıldı. Gürültüsüz ikizde, sahada değil.
  Panel raporundaki fan notu bu ölçümü yazar. `scripts/experiments/fan_step_test.py`.
- **Ajan kataloğu menüde en sonda**, "TEKNİK" başlığı altında.
- **Tez: "Ürünleşme için gerekenler"** (8 madde): canlı BMS bağlantısı, kurumsal giriş
  ve roller, bildirim, çoklu ünite ve veritabanı, kalibrasyon, saha verisi, pilot kabul
  ölçütleri (alıcının önerisi, ölçülmedi), kurulum ve işletim.

## 0.22.0 — Kapanış turu: kaba sensörde donma kuralı, sade olay listesi (motor 0.8.0)

İkinci dış incelemenin bütün maddeleri önce yeniden üretildi; sayılar
[THESIS_CONCLUSION.md](docs/THESIS_CONCLUSION.md) bölüm 3 ve 6'da,
`scripts/experiments/review_conditions.py` ile yeniden üretilir.

- **Motor 0.8.0 — donma kuralı kaba sensörde yanlış alarm vermez.** Motor 0.7.0,
  sıcaklıkları 0,5 °C'ye yuvarlanmış normal pencerelerde koşula göre 6/20 ile 20/20,
  1 °C'de 0/20 ile 20/20 "veri yetersiz" veriyordu. Artık diğer sensörden istenen değişim
  en az 0,25 °C ve verideki ölçüm adımının en az 3 katıdır. 0,1 / 0,5 / 1 °C'de yanlış
  alarm 120 ve 884 normal pencerede 0'dır. Bedeli: kaba sensörde gerçek donma daha az
  yakalanır (0,5 °C'de giriş 54/120, referans 45/120; 1 °C'de 15/120 ve 1/120). Ham
  veride ve 0,1 °C'de sonuçlar değişmedi. 2 adım denendi, yanlış alarmı bitirmedi.
- **Eski kayıtlar aynen yeniden oynatılır.** Yeni şart politikada kapatılabilir bir
  alandır ve olay kimliğine katılmaz. Motor 0.7.0 kayıtları bu şart kapalıyken, 0.6.1
  kayıtları ayrıca donma ve kapasite kuralları kapalıyken birebir aynı sonucu verir
  (gerçek bir 0.7.0 kaydıyla test edildi). 22 vakalık değerlendirmenin bütün vaka
  sonuçları ve fan, sapma, kapasite ölçümleri değişmedi.
- **Eksik veri cümlesi tek kez.** "Bazı ölçümler eksik ve bazı sensör değerleri eksik"
  yerine "bazı sensör ölçümleri eksik".
- **Olay incelemeleri kuyrukla açılır.** Tablo 1.471. pikselden 352. piksele çıktı
  (1366 px genişlik, temiz demo): üstteki tesis görünümü, iki grafik ve üç sayaç kartı kaldırıldı; sayılar kuyruk
  başlığında tek satırdır. Tesis görünümü ve grafikler olay ayrıntısında kalır.
- **Fan uyarısı iki kısa cümle.** "İkisi karışabilir" ve ayırt edici kontrol; %81 ve
  fan adım testinin tamamı "Ayrıntı" altında kapalı, PDF'te açık.
- **Akış laboratuvarı kayıpsız aktarımla açılır.** Gecikme ve tekrar profilinde normal
  senaryo 20 tohumun 19'unda "veri yetersiz" veriyordu; kayıpsız aktarımda 20/20
  "belirti yok". Gecikmeli profil seçenek olarak kaldı.
- **Model sınırları tezde.** Yalnız simülasyonla eğitim (gerçek bina verisinde 0/44),
  fan kaybı–uyumsuzluk karışması, 0,5 °C sapma, yalnız iki sensörde donma kontrolü ve
  panelden CSV yüklenememesi bölüm 6'da sınır olarak yazıldı. Kaba çözünürlükte sıcaklık
  artışı kuralının da etkilendiği (7 kW'ta adaysız inceleme) ölçüldü ve yazıldı;
  değiştirilmedi.
- `docs/demo.md` temiz kurulumda yeniden doğrulandı; eski demo kayıtlarını kenara alan
  adım eklendi.

## 0.21.0 — Donmuş sensör, kapasite sınırı ve dürüst fan uyarısı (motor 0.7.0)

Dış incelemenin bütün bulguları önce yeniden üretildi; sayılar ve yöntem
[THESIS_CONCLUSION.md](docs/THESIS_CONCLUSION.md) bölüm 2–3 içinde,
`scripts/experiments/review_conditions.py` ile yeniden üretilir.

- **Motor 0.7.0 — donmuş sensör.** Giriş veya referans sıcaklık sensörü en az 60 s
  aynı değeri gösterirken aynı bölgedeki diğer sensör en az 0,25 °C değiştiyse veri
  kalitesi hatası verilir ("veri yetersiz") ve kontrol adımı önerilir. İncelemenin
  denemesi (30. örnekten sonra sabit sensör) 0.6.1'de 20/20 "belirti yok" verirdi,
  şimdi 20/20 "veri yetersiz". Eşik 884 normal pencerede seçildi: 0,1 °C'ye
  yuvarlanmış veride yanlış alarm 0/884; yalnız süreye bakan kural 599 s'lik sabit
  kalmalara alarm verirdi.
- **Motor 0.7.0 — kapasite sınırı.** "İnceleme gerekli" bir raporda son üçte birdeki BT
  yükü anma soğutma kapasitesinin en az %70'iyse "Soğutma kapasitesi sınırda" gözlemi
  ve kapasite kontrol adımı eklenir. 420 normal pencerede nedensiz çıkan 108
  incelemenin hepsi artık bu açıklamayı taşır. Gözlem kendi başına alarm üretmez;
  hiçbir pencerenin durumu değişmedi.
- **Eski kayıtlar yeniden oynatılır.** Yeni kurallar politikada kapatılabilir alanlardır;
  motor 0.6.1 kayıtları bu kurallar kapalıyken yeniden oynatılır ve birebir aynı
  sonucu verir (iki gerçek 0.6.1 kaydıyla test edildi). Yeni alanlar olay kimliğine
  katılmaz. Daha eski motor kayıtları yine açıkça reddedilir. 22 vakalık
  değerlendirmenin bütün vaka sonuçları 0.6.1 ile aynıdır.
- **Fan uyarısı.** Fan performans kaybı veya fan uyumsuzluğu adaylardan biri olduğunda
  özet kartı ikisinin karışabildiğini, sentetik isabetin yaklaşık %81 olduğunu, yüksek
  olasılığın kesinlik olmadığını ve ayırt edici fan adım testini yazar. Zor koşulda fan
  kaybı 30 çalışmanın 14'ünde aday listesinde hiç yoktu; bu yüzden uyarı tek aday
  için de gösterilir.
- **Listelerde neden.** Olay incelemeleri tablosu ve "Son olaylar" kartı her olayın
  olası nedenini gösterir (öncü aday, "Veri yetersiz", "Soğutma kapasitesi sınırda",
  "Arıza bulunmadı"). Olay özeti API'de `latest_fault_code` ve
  `latest_capacity_limit` alanlarını taşır.
- **Operasyon merkezi** yalnızca ekipman filosu ve son olaylardan oluşur. Başka ekranları
  tekrar eden sanal tesis görünümü, uzman katmanları ve açık/kapalı halka kaldırıldı;
  açık/kapalı sayısı "Son olaylar" başlığında tek satırdır.
- **Demo** ikinci sanal üniteye (`synthetic-unit-02`, toplu iş yükü) bir normal çalışma
  kaydı ekler; demo artık beş analiz kaydeder. Fan kaybı kaydı listelerin başında kalır.
- **Geçmiş eşleşmeleri** aynı benzerlik ve adayları taşıyan satırları birleştirip kayıt
  sayısını yazar.
- README amaç, kurulum, demo, sonuçlar ve sınırlara indirildi. `docs/demo.md` değerleri
  temiz bir kurulumda yeniden ölçüldü.
- Değişmeyen sınırlar tezde yazıldı: sınıflandırıcı yalnız simülasyonla eğitildi (gerçek
  bina verisinde 0/44), 1 °C altı sensör sapması yakalanmıyor (0,5 °C: 0/20).

## 0.20.2 — Özet ilk ekranda ve basılabilir rapor (motor 0.6.1)

- Uygulama sürümü 0.20.2: panel değiştiği halde sürüm 0.20.1 kaldığı için mevcut
  kurulumlarda `uv sync --locked --no-editable` paketi yenilemiyor ve eski arayüzü
  bırakıyordu. Sürüm artınca `uv sync` paketi kendiliğinden yeniden kurar. Motor 0.6.1
  ve model dosyası değişmedi; motor 0.6.1 kayıtları aynen yeniden oynatılır.
- PDF çıktısı Chrome'un kendi yazdırma motoruyla A4'e basılıp kontrol edildi ve
  düzeltildi: rapor paneli bütün halinde sonraki sayfaya itilmediği için özet ve
  sıcaklık grafiği ilk sayfada; "İçeriğe geç" bağlantısı her sayfaya basılmıyor;
  kartlar, tablo satırları ve başlıklar sayfa sınırında bölünmüyor. "Arka plan
  grafikleri" açıkken koyu kutular ve kenar boşlukları artık koyu basılmıyor; soluk
  ikincil yazılar koyulaştı, olasılık çubuğu iki ayarda da görünür.
- `docs/demo.md`: ölçülmüş değerlerle 5 dakikalık fan performans kaybı demosu; sonuçların
  simülasyona dayandığı ve gerçek bina verisiyle doğrulanmadığı en başta yazar.
- Olay ayrıntısı: özet (ne oldu, olası neden, ne kontrol edilmeli) sekmelerin üstüne
  alındı; 1366×800 ekranda ilk bakışta görünür ve her sekmede kalır. Başlık kutusu tek
  ince satıra indi; çalışma seçimi ve işlemler sayfa başlığına, sanal tesis şeması
  Telemetri sekmesine, kimlikler Geçmiş sekmesine taşındı.
- "İnceleme gerekli" yalnızca özet etiketinde yazar. Aday kartında olasılık bir kez
  (çubukta) yazar; "Korundu" + "Aday neden" yerine tek etiket: *Desteklenen / Belirsiz /
  Zayıf aday*. Motor ve rapor metni değişmedi; yalnızca panel gösterimi.
- "PDF olarak kaydet" başka sekmedeyken de tam raporu yazdırır.
- Operasyon merkezi: alttaki kartları tekrar eden dört sayı kutusu ve ikinci kuyruk
  bağlantısı kaldırıldı; son çalışmanın grafikleri kapalı açılır bölümde (sayfa 2335 →
  1752 px).

## 0.20.1 — Sade ekran ve dürüst anlatım (motor 0.6.1)

- Olay raporunun ilk görünümü yalnızca özet, sıcaklık grafiği ve neden adaylarından
  oluşur. Gözlemler, enerji göstergesi, model değerlendirmesi, what-if, eksik veri,
  doküman kaynakları ve geçmiş eşleşmeleri kapalı açılır bölümlerdir; PDF çıktısında
  hepsi açılır.
- Olay başlığı ile sanal tesis kutusundaki tekrar azaldı: ajan adımı sayısı teknik
  ayrıntılara taşındı; tesis kutusu zamanı ve örnek sayısını başlığa bırakır.
- "Ne oldu?" etiket listesi yerine düzgün bir Türkçe cümledir.
- Ajan kataloğu: F02 "Sözcük tabanlı doküman araması" olarak adlandırıldı; araç adları
  "Teknik ayrıntı" altında; "12 uzman çalışıyor" kutusu koyu temaya uyar (tüm nötr
  bildirimler).
- Demo doküman notları tamamen Türkçe (`demo-2`); sözcük araması aynı notları bulur.
- Model hatası dürüst etiketlenir: `canovatwin analyze` referans üreteci D06 ile aynı
  denklemi kullandığından çıktı "öz-tutarlılık, doğrulama değil" notu taşır; panel bu
  kayıtlarda "Uygun" yerine "Öz-tutarlılık" gösterir. Raporun sınırlama cümlesi artık
  tesisin her zaman modelden farklı olduğunu iddia etmez. Rapor metni değiştiği için
  motor 0.6.1'dir; 0.6.0 kayıtları yeniden oynatılmaz, açıkça reddedilir.
- `docs/THESIS_CONCLUSION.md`: sentetik sonuçlar, fan ikilisindeki ~%81 sınırı ve
  gerçek bina verisindeki 0/44 sonucu tek sayfada.
- `scripts/experiments/model_error_by_generator.py`: üreteç başına D06 hatası
  (referans 0,020 °C, dynamic-1.0 0,000 °C, dynamic-1.1 0,096 °C ortalama MAE).

## 0.20.0 — Dış inceleme düzeltmeleri (motor 0.6.0)

- Model hatası artık sıfır değil: varsayılan `dynamic-1.1` tesisi gizli ısıl
  kapasite/iletkenlik sapması ve sayaç hatası taşır; D06 ayrıca "sıcaklık sabit
  kalır" kıyas RMSE'sini yayımlar. `dynamic-1.0`, `evaluation-1.0` ve
  `twin-dataset-1.0` birebir yeniden üretilebilir.
- Başlangıç verilmeyen pencereler geriye doğru üretilir; API, CLI, akış ve demo
  verisi gelecek tarihli ölçüm taşımaz.
- A03 arıza başlangıç anını tahmin eder (`change_onset_s`); panel bunu sıcaklık
  grafiğinde, üretim metadatası varsa enjekte edilen başlangıçla birlikte işaretler.
- Rapor `next_checks` taşır; fan kaybı/fan uyumsuzluğu ikilisinde ayırt edici fan
  adım testi ilk sıradadır.
- Sınıflandırıcı `fault-signature-v2`: `dynamic-1.1` ve %10 referans üretici
  karışımıyla yeniden eğitildi; yanlış alarm eşiği Wilson üst sınırıyla seçilir.
  Test: ilk tahmin %94,8, macro F1 %95,2, yanlış alarm %1,8.
- Panel: sade sonuç özeti, PDF olarak kaydetme, enerji göstergesi, birleşik aday +
  eleştiri görünümü, teknik kimlikler katlanır bölümde, Türkçe uzman/gözlem/what-if
  adları, yalnızca çalışan uzmanlar + yol haritası satırı, okunabilir koyu kartlar,
  mobil menü.
- `canovatwin-api demo`: tek komutla örnek veri, sunucu ve otomatik giriş bağlantısı.
- Sprint ve teslim raporları `docs/archive/` altına taşındı; USAGE sürüm bilgisi düzeltildi.
- EVALUATION: eşik yöntemi ile ajanların karşılaştırmasının tez tartışması ve gerçek
  veri doğrulamasının bugünkü sınırları.
- Halka açık LBNL AFDD deney verisiyle (62 gün) ilk gerçek veri denemesi: sistem teşhis
  üretmedi ve ölçülmeyen kanalları sensör kaybı saydı; sonuçlar `docs/PUBLIC_DATA_LBNL_AFDD.md`.
- `TelemetryWindow.unmeasured`: kaynağın hiç ölçmediği kanallar beyan edilir. A02 bunları
  eksik ölçüm saymaz, `QUALITY_UNMEASURED_CHANNELS` yazar ve F03 sensör kaybı önermez;
  eşik yöntemi de çekimser kalır. Dış veri incelemesi eşlenmeyen kanalları otomatik beyan
  eder. LBNL verisinde yanlış F03 adayı 62/62 günden 1/62 güne indi. Boş alan JSON'a
  yazılmaz; mevcut kimlikler değişmez.
- Aday olasılık metni kesinlik iddia etmez: "model olasılığı > %99 (simülasyonda eğitildi)".

## Öğrenilmiş arıza imzası (motor 0.5.0)

- Dijital ikizden 24.000 etiketli pencereyle eğitilmiş imza sınıflandırıcısı B03 adaylarını sıralar;
  4.000 görülmemiş test penceresinde ilk tahmin %93,9, ilk iki tahmin %99,8, arıza kümesi macro F1 %94,6.
- A03 dokuz sınıf olasılığını ve eğitim uzaklığını kanıt olarak yayımlar; F03 bunları ham pencereden yeniden hesaplar.
- Dağılım dışı pencereler kurallara döner ve rapor bunu belirtir.
- Kalitesi yetersiz pencereler kanıtlı veri arızalarını (F03 sensör kaybı, F08 haberleşme kaybı) aday gösterir.
- `canovatwin-train` ve `canovatwin-site-rows`: tekrar üretilebilir eğitim ve etiketli saha verisiyle yeniden eğitim.
- Motor 0.5.0: 0.4.0 kayıtları okunur, fakat yeni motorla aynı sonuç iddiasıyla yeniden oynatılmaz.

## Önceki — Kanıt zaman bağlamı

- Seçili kanıtın kaynak ölçümleri üç kanallı zaman grafiğinde işaretlenir.
- On bileşenli ajan evrim planı ve kabul sınırları belgelendi.
- opentelemetry-api 1.45.2 güvenlik düzeltmesi.

All notable changes to CanovaTwin X are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
the project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
while it remains a research prototype (`0.x`: minor versions may change behaviour).

Two version numbers exist: the **application** version (`pyproject.toml`) and the
**analysis engine** version (`ENGINE_VERSION`), which guards replay compatibility
of stored analyses. The engine version only changes when diagnostic behaviour changes.

> The "Sprint N" labels below refer to the internal development sprints documented
> in `docs/archive/sprints/SPRINT_N_REPORT.md`. They are different from the GitHub milestones
> (Sprint A1-A6, Phase B), which describe the academic and Canovate roadmap.

## 0.19.0 — 2026-11-08

- Add read-only evidence inspection with search, exact producer filtering,
  source-reading pagination and explicit final-report references.
- Link report evidence and producer steps inside the selected recorded run;
  show recorded durations, failure codes and exact agent/task output matches.
- Preserve missing readings and distinguish producer-level provenance from task
  dependencies; keep the engine at 0.4.0 with 12 implemented specialist roles.
- Document completion by capability and role count without an unsupported overall percentage.

## [Unreleased]

### Added
- MIT `LICENSE`.
- `CODE_OF_CONDUCT.md` and this changelog.
- GitHub project management: milestones, labels, product backlog issues
  (US-01 to US-14) and the public roadmap board.

### Changed
- README licensing and distribution statement updated: the repository is public
  and released under the MIT License.
- Contribution and security documentation aligned with the public repository;
  MIT license metadata and distribution files included in Python packages.

### Fixed
- OpenAPI error descriptions no longer depend on Python's HTTP reason phrases;
  Python 3.12 now generates the same panel contract as Python 3.13 and 3.14.
- Added the missing repository handoff report linked from the README.

### Operator interface refresh (0.17.0 candidate)
- Shared dark operational theme and SVG navigation, recorded-data operations center, fleet visuals, bounded incident distribution and agent implementation map.
- Accessible chart series toggles and stored-sample inspection with explicit missing readings.

## [0.18.0] - 2026-11-02 (engine 0.4.0)

### Added
- Read-only, paginated asset run history across incidents/replays and a panel run picker.
- Shared-scale recorded-run curves for four channels, with explicit elapsed origins and preserved missing/time gaps.
- API identity/pagination/authorization regressions and UI selection/curve semantics tests. No migration or dependencies.

## [0.17.0] - 2026-11-02 (engine 0.4.0)

### Added
- Reader-accessible recorded-run comparison panel, incident-history selection links, explicit missing values, input differences and measurement-window warnings.
- Versioned JSON comparison export, minimum/maximum readings and accessible field-specific validation.
- UI regression coverage for reader routes, history selection, validation, missing values, incompatible runs/retry, stale responses, JSON content and credential-free URL encoding.

## [0.16.0] - 2026-10-31 (engine 0.4.0)

### Added
- Authenticated, read-only comparison of two distinct persisted runs belonging to one asset.
- Eleven-channel available-reading statistics and candidate-minus-baseline deltas, explicit missing values, transport counters and input differences.
- Numeric overflow rejection, deterministic replay comparison and read-only history regression tests; installed-wheel HTTP coverage and generated panel contracts.

### Scope
- Comparison is descriptive; no causal ranking, electrical savings or PUE inference. Panel selection/visualization follows separately. No new agents, dependencies or database migration.

## [0.15.0] - 2026-10-31 (engine 0.4.0)

### Added
- Read-only configured/observed asset catalog, canonical sensor units and per-asset history summaries.
- Asset workspace with saved telemetry, missing-value counts and scoped incidents; selected assets carry through scenario and stream generation/replay.
- Bounded local synthetic asset definitions with default operating conditions and preserved legacy IDs/history.

### Fixed
- Filter historical cases by asset before pagination so other assets cannot starve the matching window.
- Preserve pre-catalog transport fingerprints and old configuration compatibility.

## [0.14.0] - 2026-10-31 (engine 0.4.0)

### Added
- Deterministic transport replay over the dynamic plant: ordered, jitter/duplicate and outage profiles.
- Strict saved transport recipe, event trace, fingerprint and accepted-window consistency checks; metadata survives analysis replay and application restart.
- Authenticated stream analysis API and operator workspace with virtual connection/freshness, telemetry graph, paginated delivery trace and JSON export.
- Backward-compatible optional transport metadata for existing history records.

## [0.13.0] - 2026-10-31 (engine 0.4.0)

Sprint 12: publisher-pinned AAU server-room measurement case study.

### Added
- Offline adapter for two small Zenodo v5 supplementary CSVs, pinned to
  publisher checksums and explicit fixed UTC offset assumption.
- Exact timestamp join, time-separated three-way split with embargo, canonical
  intake validation and provenance-bound exploratory review.
- Dataset-specific documentation of real measurement results and limitations.

### Notes
- No raw third-party data is committed. Missing cooling and fan channels remain
  absent; unknown fault labels prevent diagnostic accuracy claims.

## [0.12.0] - 2026-10-30 (engine 0.4.0)

Sprint 11: recoverable, bounded offline telemetry journal.

### Added
- Transactional SQLite journal for append, drain, disconnect and reconnect.
- Hash-chained event sequence verified during startup; deterministic replay of
  pending data, committed window, watermark and connection state.
- Explicit concurrent-writer, corrupted-record, failed-write and event-limit
  failures, plus an installed-wheel recovery smoke test in CI.

### Notes
- This detects accidental corruption, not an attacker who can rewrite the
  database and hashes. No live gateway or automatic PLC connection is present.

## [0.11.0] - 2026-10-30 (engine 0.4.0)

Sprint 10: bounded event-time collector for offline telemetry replay.

### Added
- Explicit event-time and arrival-time handling, bounded out-of-order buffer,
  duplicate/late rejection, connection and freshness state, and a committed
  synthetic telemetry window for existing analysis contracts.
- Deterministic tests for ordering, backpressure, clock guards and reconnects.

### Notes
- No PLC transport, external dataset bypass, durable stream log or control
  command is included. The analysis engine and stored replay semantics are unchanged.

## [0.10.0] - 2026-10-30 (engine 0.4.0)

Sprint 9: provenance-bound exploratory review of declared external telemetry.

### Added
- A bounded CSV partition window adapter that retains absent channels as
  missing values and runs the existing deterministic core6 path after complete
  manifest validation.
- Explicit `declared_external` evidence provenance, `external_review` run mode,
  unknown-label status and mandatory human review even for clear results.
- An offline CLI review option; direct external claims through the HTTP analysis
  endpoint are rejected. Existing synthetic replay and evaluation stay intact.

### Notes
- Declared source and license remain unverified. No field diagnosis accuracy,
  actual external dataset, PLC access or actuator command is claimed.

## [0.9.0] - 2026-10-30 (engine 0.4.0)

Sprint 8: offline external dataset intake boundary.

### Added
- Strict manifest for declared source/license, CSV checksums, canonical channel
  units, expected sampling interval and asset/time-isolated splits.
- Bounded CSV validator with unit conversion, timestamp order, missing/out-of-range
  and gap counts, and normalized-content leakage checks across splits.
- `canovatwin-dataset` CLI with a non-overwriting JSON report. It does not fetch
  data, run diagnostics or present declared provenance as verified.

### Notes
- No independent dataset is bundled or scored. The analysis engine remains 0.4.0;
  no new agent, physical command or LLM call was introduced.

## [0.8.0] - 2026-10-30 (engine 0.4.0)

Sprint 7: reproducible synthetic evaluation foundation.

### Added
- Versioned seed-disjoint manifests with configuration/content leakage checks.
- Evaluation-only fault onset, severity, noise and missing-sensor variation.
- Independent threshold baseline alongside core6 and mvp12 comparisons.
- Per-case results, explicit alarm/candidate metrics, blocked-run coverage,
  latency, role count and model metrics; JSON/CSV/Markdown exports via `canovatwin-evaluate`.
- Installed-wheel evaluation smoke test in CI and 33 historical generator checksums.

### Notes
- This is a synthetic benchmark, not field validation, semantic RAG or learned ML.
- Node development requirements align with the merged jsdom 30 update.

## [0.7.0] - 2026-10-29 (engine 0.4.0)

Sprint 6: dynamic synthetic operation and a fuller investigation panel.

### Added
- Dynamic synthetic model: the 11 reference scenarios run with three workload
  profiles (steady, fluctuating, batch), slowly varying ambient conditions,
  fan time constant and sensor lag.
- Reproducible experiment metadata (generator version, scenario, conditions,
  sample count, seed) stored with each run. Fault labels and experiment settings
  are never passed to the specialists.
- Panel: schematic plant view, side-by-side temperature and load/cooling charts,
  fan command/feedback chart, scenario briefing and stale-measurement warnings.

### Changed
- Replay re-analyses stored inputs, policy and sources and preserves metadata;
  records written before this version remain readable.

### Verification
- 435 Python tests (branch coverage 97.85 %) and 39 frontend tests.
- 33 dynamic combinations (11 scenarios x 3 workload profiles) checked.
- These figures are software test results, not a diagnostic accuracy score.

## [0.6.0] - 2026-10-28 (engine 0.4.0)

Sprint 5: local investigation panel.

### Added
- Self-hosted React/TypeScript panel: overview, incidents, telemetry charts,
  evidence, execution traces and scenario configuration.
- Session roles with separate read and write credentials; credentials are kept in
  browser memory only and cleared on reload or logout.
- Strict serving headers (CSP, cache control) and safe handling of a missing build.

### Fixed
- Missing temperature values are no longer drawn as zero; time axis uses real
  time differences.
- Failed activation attempts are no longer counted as executed agents.
- Stale hashed assets could survive a repeated source install; packaging now
  regenerates the panel copy and `scripts/verify_package.py` checks it.

### Verification
- 364 Python tests (branch coverage 97.74 %) and 31 frontend tests.

## [0.5.0] - 2026-10-28 (engine 0.4.0)

Sprint 4: local HTTP API.

### Added
- Local FastAPI service with validated request/response contracts, OpenAPI
  export, loopback-only serving by default and separate read/write credentials.
- Safe error behaviour, connection and resource management.

### Verification
- 338 tests, including 96 new checks, a real HTTP smoke test and a clean-package check.

## [0.4.0] - 2026-10-28

Sprint 3: twelve-specialist offline MVP.

### Added
- Specialists A06 (missing data), B05 (historical case matching), B06
  (hypothesis critic), D02 (what-if design), D06 (model validation) and F02
  (cited keyword search over local demo notes). 12 of 36 registered roles are
  now implemented as deterministic specialists.

### Notes
- Retrieval is keyword based; semantic RAG and LLM orchestration are not implemented.
- What-if comparisons use an illustrative reduced model, not a calibrated one.

## [0.3.0] - 2026-10-28

Sprint 2: persistent analysis history.

### Added
- SQLite persistence with atomic writes, incident lifecycle, audit trail,
  optimistic revision checks and verified reads.
- Replay of stored inputs for reproducible re-analysis.

### Verification
- 181 tests passing.

## [0.2.0] - 2026-10-28

Sprint 1: adaptation to the original architecture.

### Added
- 36-role agent catalog with registry, permissions and bounded execution budgets.
- Time-series and data-quality checks, hypothesis and evidence chain, conditional
  routing and a synthetic cooling system.
- Reproducible development setup with locked dependencies.

[Unreleased]: https://github.com/canovatwin-labs/canovatwin-x/compare/main...HEAD
