# Yerel inceleme paneli

Panel, uygulama 0.27.0 ile aynı Python servisinden açılır (motor 0.13.0).
Çalışma sırasında internet, Node.js, ayrı bir ön yüz sunucusu veya LLM gerekmez.

## Kullanım

Proje klasöründe kilitli Python kurulumunu yapın:

```sh
uv sync --locked --extra dev --no-editable
.venv/bin/canovatwin-api init
.venv/bin/canovatwin-api
```

En hızlı yol `.venv/bin/canovatwin-api demo` komutudur: ayrı bir demo yapılandırması ve iki sanal ünite için beş örnek analiz hazırlar, paneli anahtar kopyalamadan açan bir bağlantıyla tarayıcıyı başlatır. Bağlantıdaki anahtar (`#access=…`) sayfa açılır açılmaz adres çubuğundan ve tarayıcı geçmişinden silinir; yalnızca yerel makinede kullanın.

`init` yalnızca ilk kurulum içindir. Mevcut `.local/api-config.json` dosyasını silmeyin veya üzerine yazmayın. Yapılandırma zaten varsa doğrudan servisi başlatın. Tarayıcıda `http://127.0.0.1:8000/panel/` adresini açın. Özel yapılandırmada port değişmişse o portu kullanın.

Yerel yapılandırmadaki `read_token` ile geçmişi ve raporları okuyabilirsiniz. `write_token` ayrıca analiz, yeniden analiz ve durum değişikliğine izin verir. Anahtar bu servise gönderilir; URL, log, localStorage veya sessionStorage'a yazılmaz. Sayfa yenileme ve oturumu kapatma bellekteki oturumu temizler. Yerel yapılandırmayı ve anahtarları paylaşmayın.

### Ekranlar

- **Ekipmanlar:** Yapılandırılmış sentetik üniteler, saha ekipmanı ("Saha verisi (yüklenen)", `site-upload-01`; modeli yoktur, yalnız yüklenen dosyaları alır) ve geçmişte gözlenen diğer kimlikler. Saha ekipmanının sayfasında "Bu ekipmana dosya yükle" düğmesi vardır; senaryo ve akış düğmesi yoktur. Kartlar türünü yazar: sentetik ünite "YAPILANDIRILMIŞ / SENTETİK" (Operasyon merkezinde "SANAL ÜNİTE"), saha ekipmanı "SAHA VERİSİ", geçmişte gözlenen kimlik "YALNIZCA GEÇMİŞTE GÖZLENDİ" ("GÖZLENEN KİMLİK"). Ekipman ekranında tüm kayıtlardan hesaplanan sayaçlar, son pencere, birim/sensör sözleşmesi ve yalnızca o ekipmanın olayları görünür. Senaryo ve aktarım formu hedefi korur. Tanım, varsayılan ve eski kayıt kuralları [ASSETS.md](ASSETS.md) içinde açıklanır.
- **Operasyon merkezi:** Yalnızca ekipman filosu (ekipman ve kayıtlı analiz sayısı başlıkta) ve son olaylar. Son olaylar kartı her olayın olası nedenini olay listesiyle aynı kısa ifadeyle (öncü aday, "Veri yetersiz", "Belirti yok (kısmi kapsam)", "Soğutma kapasitesi sınırda", "Yük artışıyla uyumlu", "Neden belirlenemedi (kısmi kapsam)" veya "Arıza bulunmadı"), ekipmanını ve kimliğini, başlığında da son 10 olayın açık/kapalı sayısını gösterir. Başka ekranları tekrar eden bloklar kaldırıldı: sanal tesis şeması Olay incelemeleri sayfasında ve olayın Telemetri sekmesinde, uzman katmanları Ajan kataloğundadır.
- **Olay incelemeleri:** Sayfa doğrudan inceleme kuyruğuyla açılır; üstünde tesis görünümü veya grafik yoktur (bunlar olay ayrıntısındadır). Durum filtresi "İnceleme bekleyenler (açık ve inceleniyor)" ile açılır; "Tüm durumlar" kapalı olayları da gösterir. Belirti bulunmayan sonuçlar (arıza bulunmadı ya da kısmi kapsamda ölçülen kanallarda belirti yok) olay olarak kaydedilir ama otomatik kapanır ve kuyruğa girmez; listede "Otomatik · incelenecek bulgu yok" notunu taşır. Aynı pencerenin sonraki bir analizi (ör. ekipman ayarı değiştikten sonra yeniden yükleme) bakılması gereken bir sonuç verirse olay kendiliğinden yeniden açılır ve kuyruğa girer; denetim izinde "Sonraki bir analiz inceleme gerektiriyor; olay otomatik yeniden açıldı" yazar. Kişinin kapattığı olay kapalı kalır. Kuyruk boşsa bunu ve kapalıları görmek için "Tüm durumlar"ın seçileceğini yazar. Olası neden raporun ifadesinin kısa biçimidir: eksik kanallı dosyada "Destekli aday yok" yerine "Neden belirlenemedi (kısmi kapsam)", ölçülen yük arttıysa "Yük artışıyla uyumlu". Onarlı sayfalama, son rapor, olası neden ve çalışma sayısı. Kuyruk başlığındaki tek satır yalnızca görüntülenen sayfayı özetler; toplam olay sayısı olarak sunulmaz. Kuyruğun altında "Teknisyen geri bildirimi" kartı, kişinin kapattığı olayların kapanışta seçilen sonucunu sayar (doğru teşhis, yanlış alarm, başka neden, bilinmiyor, geri bildirimsiz); otomatik kapanan olaylar "Otomatik kapanan" satırında ayrı sayılır ve geri bildirim oranına girmez. Her olayın en son kapanışı sayılır; yeniden açılan olay sayımdan çıkar. Sayım analiz sonucunu etkilemez.
- **Olay ayrıntısı:** Başlıkta ekipman, zaman aralığı, ölçüm sayısı, kaynak ve olay durumu tek ince satırdadır; çalışma seçimi, yeniden analiz ve karşılaştırma sayfa başlığının sağındadır. Özet bu satırın hemen altında, sekmelerin üstünde durur; 1366×800 ekranda ilk bakışta görünür ve her sekmede kalır. "İnceleme gerekli" yalnızca özetin etiketinde yazar. Sanal tesis şeması Telemetri sekmesindedir; olay ve çalışma kimlikleri Geçmiş sekmesindeki "Teknik ayrıntılar" altındadır.
- **Yeni analiz:** Sayfa sırası: ekipman seçimi ve o ekipmanın analiz ayarları, **CSV dosyasından analiz** kartı, sentetik senaryo formu. Üstteki ekipman seçimi yalnız saha ekipmanlarını listeler ve "Saha verisi (yüklenen)" ile açılır; yapılandırmada saha ekipmanı yoksa bütün ekipmanları listeler ve dosyanın seçilen üniteye kaydedileceğini yazar. Senaryo formunun kendi "Sentetik ünite" seçimi vardır ve yalnız sentetik üniteleri listeler; API de sentetik deneyi saha ekipmanına, yüklemeyi tanımsız ekipmana kaydetmez. Ekipman ve ayarları API yapılandırmasından gelir; panelden eklenemez. CSV kartı seçili ekipman için bir dosyayı `canovatwin-dataset` doğrulayıcısından geçirir ve o ekipmanın kaydı olarak saklar. Sınırlar kartta yazar: en fazla 1 MB, UTF-8, virgül ya da noktalı virgül ayırıcı, ilk satır sütun adları, ISO 8601 zaman, nokta ya da virgül ondalık, dosyanın tamamı biçim için denetlenir (en çok 100.000 satır), analizde yalnız son 3–600 satır incelenir. Dosya seçilince ayırıcı ilk satırdan tahmin edilir (noktalı virgül varsa ondalık virgül); ikisi de elle değiştirilebilir. Ofseti olmayan zamanlar için saat dilimi seçilir: ekipmanın `timezone` ayarı, yoksa Europe/Istanbul; "Yok" seçilirse her zaman damgası ofset taşımalıdır. Dosyadaki satır sayısı incelenecek satırdan fazlaysa kart "yalnız son N satır incelenecek" uyarısını gösterir. Zaman sütunu ve her kanal için sütun ve birim basit seçim listeleriyle eşlenir; adı kanal adı veya Türkçe etiketiyle aynı olan sütun önceden seçilir. Eşlenmeyen kanal "ölçülmüyor" sayılır; 11 kanalın hepsi yoksa neden teşhisi yapılmaz, ölçülen giriş sıcaklığındaki artış veya yüksek değer "neden belirlenemedi" diye bildirilir. Ölçülen kanallarda anormallik yoksa ve pencere en az 60 s ve 30 satır, en fazla 12 saatse sonuç sarı "Veri yetersiz" değil, gri "Belirti yok (kısmi kapsam)" olur (motor 0.12.0: donmuş ya da sabit giriş, 5 °C altı giriş veya dönüş ile besleme arasında fark olmaması bu sonucu engeller; motor 0.13.0: 12 saatten uzun pencere "Pencere çok uzun" gözlemiyle "Veri yetersiz" kalır); özet kartı "Arıza belirtisi yok · yalnız ölçülen kanallara bakıldı" der ve küçük arızaların ölçülen kanallarda eşiğe ulaşmayabileceğini yazar. Doğrulayıcının hatası Türkçe ve dosya satır numarasıyla gösterilir (başlık 1. satır). Okuma oturumunda kart kapalıdır.
- **CSV'den gelen kayıt:** Olay listesinde ekipman kimliğinin altında dosya adı yazar. Raporun özet kartı en üstte dosya adını ve "dosyadaki N satırdan yalnız son M satır incelendi" uyarısını gösterir (bütün dosya incelendiyse bunu söyler).
- **Güven bandı ve fan sınıfları:** Fan komutu/geri bildirim uyumsuzluğu her zaman, fan performans kaybı da uyumsuzlukla birlikte ilk iki adaydaysa en fazla "Orta" gösterilir; açılır ayrıntı nedenini yazar ([THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) bölüm 2).
- **Rapor:** İlk görünümde yalnızca sade özet (*Ne oldu? / Olası neden / Ne kontrol edilmeli?*; "Ne oldu?" tek bir Türkçe cümledir), arıza başlangıcı işaretli sıcaklık grafiği ve eleştiriyle birleştirilmiş neden adayları açıktır. Her aday kartında tek bir etiket (*Desteklenen / Belirsiz / Zayıf aday*) ve güven düzeyi yazar: Yüksek (olasılık ≥ 0,80), Orta (0,50–0,80) veya Düşük (< 0,50). "> %99" gibi sayılar ilk görünümde yoktur; sayı "Sayısal değer" açılır ayrıntısında "kalibre edilmedi" notuyla durur (PDF'te açılır). Özetteki olası neden de "Yüksek güven (simülasyonda eğitildi)" biçimindedir. Aday kartının açıklama cümlesinden sayı çıkarılır, "simülasyon verisiyle eğitilmiş model" notu kalır. Komut satırının metin çıktısı aynı sayıyı düzey ve "kalibre edilmedi" notuyla yazar. Gözlemlerden sonra kapalı "Kanal kapsamı" bölümü, penceredeki ölçülen kanallara göre teşhis edilebilen ve edilemeyen arıza sınıflarını gerekçesiyle listeler. Gözlemler, enerji göstergesi, model değerlendirmesi ("sıcaklık sabit kalır" kıyasıyla), what-if hesapları, eksik veri analizi, doküman kaynakları ve geçmiş eşleşmeleri kapalı açılır bölümlerdir; PDF çıktısında hepsi açılır. Neden adaylarından biri fan performans kaybı veya fan komutu/geri bildirim uyumsuzluğuysa özet kartı iki kısa cümle yazar: ikisi karışabilir; fan komutunu kısa süre değiştirip geri bildirimi izleyin. Sentetik isabet (yaklaşık %81), yüksek güvenin kesinlik olmadığı, fan adım testinin tamamı ve testin dijital ikizdeki ölçümü (orantılı okuma 80/80, yalnız "değişti mi" okuması yarı şiddette 40/80 yanılır; sahada doğrulanmadı) "Ayrıntı" altında kapalı durur; PDF'te açılır. Arıza adayı olmayan ama yükü soğutma kapasitesine yaklaşmış bir ünitede "Olası neden" "Soğutma kapasitesi sınırda · arıza adayı değil" der. Eksik kanallı dosyada ölçülen IT yükü ısınmayı açıklıyorsa "Ne oldu?" bunu yazar: yük pencere içinde arttıysa "artış yük artışıyla uyumlu" ve olası neden "Yük artışıyla uyumlu · arıza adayı değil"; yük kapasiteye yakınsa ısınmanın bununla uyumlu olduğu ve son bölümdeki yük oranı. İki durumda da ölçülmeyen kanallar yüzünden başka bir nedenin dışlanamadığı yazar. Geçmiş eşleşmelerinde aynı benzerlik ve adayları taşıyan satırlar tek satırda birleşir ve kayıt sayısını yazar. Tesis modelle aynı denklemden üretildiyse model değerlendirmesi "Öz-tutarlılık" der, "Uygun" demez. Kanıt kimlikleri, SHA-256 özetleri ve çalışma kimlikleri "Teknik ayrıntılar" altında kapalı durur. "PDF olarak kaydet" başka bir sekmedeyken önce Rapor sekmesine geçer, sonra tarayıcının yazdırma penceresini baskı düzeniyle açar. Eski çekirdek kayıtlarındaki boş araştırma alanı desteklenir.
- **Telemetri:** Son ölçüme dayalı sanal tesis şeması; giriş/referans sıcaklık, IT yükü/soğutma ve fan komutu/geri bildirim grafikleri ve tüm 11 sensör alanının tablosu. Eksik değerler “—”; çizgi `null` ve zaman boşluklarında kesilir. Yatay eksen gerçek geçen süredir.
- **Kanıtlar:** Metrik, değer/birim, üretici, kaynak türü ve ölçüm kimlikleri.
- **Ajan izi:** O çalışmadaki tamamlanan/başarısız adım kayıtları, araç sayıları, süre, hata kodu ve uzman çıktısı.
- **Geçmiş:** Çalışma seçimi, ayrı sayfalanan çalışma/denetim kayıtları, gerekçeler ve revizyonlar.
- **Ajan kataloğu:** Sol menüde en sonda, "TEKNİK" başlığı altında. Yalnızca çalışan 12 uzman, alanlarına göre Türkçe adlarıyla. Kalan 24 rol tek satırlık yol haritası notunda belirtilir. Katalogdan uygulanmamış rol etkinleştirme yoktur.
- **Akış laboratuvarı:** Fiziksel senaryo ve aktarım profili ayrı seçilir. Form kayıpsız aktarımla açılır; gecikme/tekrar ve bağlantı kesintisi profilleri seçenektir (gecikmeli profilde normal senaryo bile çoğunlukla "veri yetersiz" çıkar). Kaydedilen sonuç kaynak/kabul/ret/düşen sayıları, sanal bağlantı ve tazelik, grafik, filtreli aktarım izi ve JSON indirme içerir. Olay raporu ve deney sonucu arasında iki yönlü bağlantı vardır. Kaydın adresi `#/stream/RUN_ID` biçimindedir; sayfa yenilenince yeniden oturum açılması gerekir.

İnceleme durumunu kişi değiştirir; analiz yalnız olay ilk açılırken başlangıç durumunu seçer: incelenecek bulgu yoksa olay kapalı açılır ve denetim izine "Analiz penceresi kaydedildi; incelenecek bulgu olmadığı için olay otomatik kapatıldı" yazılır, yoksa açık açılır. Sonraki analizler ve yeniden oynatmalar durumu değiştirmez; bu sürümden önce açılmış olaylar kendiliğinden kapanmaz. Açık → inceleniyor, inceleniyor → açık/kapalı, kapalı → açık geçişleri vardır. Durum değişimi gerekçe ve beklenen revizyon ister. Kapatırken "Teknisyen geri bildirimi" seçimi zorunludur (doğru teşhis, yanlış alarm, başka neden, bilinmiyor); seçim denetim izine yazılır ve Geçmiş sekmesinde görünür. Çakışmada güncel revizyon alınır, yazılan gerekçe korunur ve işlem otomatik yeniden gönderilmez.

`completed` işlemin bittiğini belirtir; rapor ayrıca `clear`, `needs_review` veya `insufficient_data` taşır. `blocked` çalışmada rapor yerine engelleme nedeni görünür. Yeniden analiz sonuçları eşleşmeyebilir; farklar ayrıca gösterilir. HTTP başarısı bu ayrımları ortadan kaldırmaz.

Yazma isteğinde bağlantı koparsa kayıt yapılmış olabilir. Panel otomatik tekrar yazmaz; yeniden göndermeden önce olay geçmişini kontrol edin. Sekme kapatmak veya oturumu kapatmak, sunucuda başlamış analizi geri almaz.

## Ön yüz geliştirme

Kaynak `web/`, Python paketine giren derleme `src/canovatwin/web/` içindedir. Node.js 22.x gerekir (Vitest 5 Node 20'de çalışmaz); Node 22.23.5 ile doğrulanmıştır.

```sh
cd web
npm ci
npm run types
npm run check
```

İlk `npm ci` internet ister. Paket kilidi depodadır. `types`, güncel kaynak API şemasını veritabanı açmadan dışa verir ve TypeScript sözleşmelerini üretir. Python `.venv` kurulumu gerekir. `npm run check`, biçim, katı tip denetimi, Vitest ve üretim derlemesini çalıştırır. `npm run dev` isteğe bağlıdır; `/api` isteklerini yerel 8000 portuna iletir.

Üretim derlemesi yerel servis altında `/panel/` tabanıyla çalışır. İnternet fontu, CDN, kaynak haritası, kullanıcı anahtarı veya şirket verisi pakete eklenmez. CSP aynı kaynak kod/stil/bağlantılarına izin verir; satır içi script/stil ve çerçeveleme kapalıdır. Paket yalnızca izinli dosya türlerini sunar.

Kaynak veya derleme değiştiğinde kurulu Python paketini güncelleyin:

```sh
uv sync --locked --extra dev --no-editable --reinstall-package canovatwin-x
.venv/bin/python scripts/check.py --panel
.venv/bin/python scripts/smoke_api.py
```

`check.py --panel` iki tarafın kalite kapısıdır. Python testleri TCP bağlantısını, arayüz testleri taklit edilmemiş fetch isteklerini engeller. Gerçek HTTP kontrolü geçici veritabanı ve sunucu kullanır, sonunda kapatır.

Paket oluştururken `uv build` kullanılır. `setup.py` doğrudan çalıştırılmaz; PEP517 derlemesi, önceki paketleme alanındaki eski panel varlıklarını otomatik temizler. Derlenen wheel'i kaynakla karşılaştırmak için `python scripts/verify_package.py WHEEL_DOSYASI` komutunu kullanın.

## Doğrulama sınırları

Tarayıcı kontrolü macOS yerleşik WebKit üzerinde yapıldı: varsayılan masaüstü görünümü, 375×812, 812×375 ve 1440×900 ekran boyutları. Sekmeler ok/Home/End tuşlarıyla çalışır; alanların görünür etiketleri ve odak işaretleri vardır. Büyük tablolar kendi bölgesinde kayar. Hareket azaltma CSS kuralı bulunur. Tam WCAG uygunluğu, ekran okuyucu sertifikasyonu veya tüm tarayıcılarda uyumluluk iddiası yoktur.

375 px genişlikte üst menü "Menü" düğmesiyle açılıp kapanır; yatay taşma yoktur.

**Enerji göstergesi** ölçülen IT yükü ve soğutma gücünden trapez integrasyonuyla kWh hesaplar. Kompresör elektriği COP 3 varsayımıyla, fan elektriği 0,75 kW nominal fan ve küp yasasıyla tahmin edilir; kısmi PUE = (IT + soğutma elektriği) / IT. Bunlar ölçülmüş elektrik tüketimi değil, açıkça etiketlenmiş tahminlerdir.

Bu panel kaydedilmiş analizleri gösterir. Sürekli canlı telemetri, alarm bildirimi, hesap yönetimi, ayrı Digital Twin Lab ve geniş Agent Workbench sonraki kapsamdır.

## Sprint 6: deney ve operasyon görünümü

Yeni analiz ekranında dinamik/reference modeli seçilir. Dinamik modelde sabit, dalgalı, toplu işlem yükü; temel IT yükü, ortam sıcaklığı ve fan zaman sabiti ayarlanır. Sağdaki brifing ve zaman çizelgesi planlanan deneyi açıklar; gerçekleşmiş tanı sonucu değildir. Varsayılan deney 360 örnektir.

Olay incelemeleri sayfasındaki sayı satırı yalnızca seçili filtrenin görüntülenen sayfasını özetler. Tesis şeması ve eğriler olay ayrıntısında gösterilir. Bu ekranlar canlı izleme değildir. İletişim kaybında son ölçümün analiz saatine göre eskiliği gösterilir. Ayrıntıda aynı şema, kayıtlı deney ayarları ve ayrı fan grafiği vardır. Eksik ölçüm sıfıra çevrilmez.
