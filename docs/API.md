# Yerel API — Sürüm 1

Uygulama 0.6.0, analiz motoru 0.4.0. HTTP katmanı önceki çekirdeği kullanır; algoritma değişmediği için eski 0.4.0 analizleri aynı motorla yeniden çalıştırılabilir.

## Kurulum ve başlatma

Proje klasöründe:

```sh
uv sync --locked --extra dev --no-editable
.venv/bin/canovatwin-api init
.venv/bin/canovatwin-api
```

İlk komut bağımlılıkları kurar. `init`, `.local/api-config.json` içinde iki farklı rastgele anahtar oluşturur; anahtarları terminale yazmaz ve mevcut dosyanın üzerine yazmaz. Dosya izinleri yalnızca sahibinin okuyup yazabileceği `0600` olarak ayarlanır. `.local/` Git dışında tutulur. Sunucu yalnızca `127.0.0.1:8000` üzerinde dinler ve `Host` başlığı `127.0.0.1` veya `localhost` olmayan istekleri `400 INVALID_HOST` ile reddeder; yabancı bir alan adını bu makineye yönlendiren sayfa (DNS rebinding) yanıt okuyamaz. Yanıtlarda sunucu adı yazmaz. Yeni geçmiş veritabanı da `0600` ile oluşturulur. Durdurmak için terminalde Ctrl+C kullanılır.

Canlılık: `http://127.0.0.1:8000/health`. OpenAPI sözleşmesi: `http://127.0.0.1:8000/openapi.json`. Bu iki uç anahtar istemez; analiz verisi veya yapılandırma döndürmez. Swagger/ReDoc için dış CDN varlıkları yüklenmez; bu sürümde tarayıcı tabanlı etkileşimli API konsolu yoktur. OpenAPI JSON çevrimdışı istemci geliştirme için kullanılabilir.

Farklı dosya için `canovatwin-api --config DOSYA`; ilk oluşturma için `canovatwin-api init --config DOSYA`. Veritabanı yolu göreliyse yapılandırma dosyasının bulunduğu klasöre göre çözülür. Varsayılan veritabanı `.local/history.sqlite3` olur; CLI ile aynı dosya kullanılabilir.

## Yetkiler

Korumalı istekte `Authorization: Bearer ANAHTAR` başlığı gerekir.

- `read_token`: katalog, olay, çalışma ve denetim geçmişini okur.
- `write_token`: okuma yanında analiz, replay ve durum değişimi yapar.

Yanlış/eksik anahtar 401, okuma anahtarıyla yazma 403 döndürür. Anahtar URL'ye, analiz girdisine veya tarayıcı kaynak koduna konulmamalıdır. Sunucu denetim kaydına `api-reader`/`api-writer` rolünü yazar; istemci `actor` alanı gönderemez. Bu, paylaşımlı yerel erişim yetkisidir; kurumsal kişisel hesap veya JWT oturumu değildir.

## Uçlar

- `GET /health`: servis canlılığı.
- `GET /api/v1/health`: yetkili veri deposu kontrolü; uygulama/motor sürümü ve 36/12 rol sayıları.
- `GET /api/v1/agents`: 36 rolün tanımı ve durumu.
- `GET /api/v1/assets`: yapılandırılmış/gözlenen ekipman listesi; `configured_only`, `limit`, `offset`.
- `GET /api/v1/assets/runs?asset_id=...`: ekipmanın bütün olaylarındaki koşumlar; okuma yetkisi, limit/offset ve en yeni kayıt sırası. Bilinen boş ekipmanda boş liste, bilinmeyende 404.
- `GET /api/v1/assets/detail?asset_id=...`: ekipman özeti ve kanonik sensör sözleşmesi.
- `GET /api/v1/incidents`: olay listesi; `asset_id`, `status`, `pending`, `limit`, `offset` filtreleri. `pending=true` (uygulama 0.25.0) yalnız açık ve incelenen olayları, yani inceleme kuyruğunu verir. Her özet son raporun gözlem kodlarını (`latest_observation_codes`) ve olayın servis tarafından otomatik kapatılıp kapatılmadığını (`auto_closed`) taşır.
- `GET /api/v1/incidents/{incident_id}`: güncel durum, revizyon ve son çalışma özeti.
- `GET /api/v1/incidents/{incident_id}/runs`: çalışma özetleri.
- `GET /api/v1/incidents/{incident_id}/audit`: denetim geçmişi.
- `GET /api/v1/comparisons?baseline=RUN-...&candidate=RUN-...`: aynı ekipmanın iki farklı kaydını salt okunur karşılaştırır; [sözleşme ve sınırlar](COMPARISON.md).
- `GET /api/v1/runs/{run_id}`: saklanan girdi, politika, sonuç ve kaynak snapshot'ları.
- `GET /api/v1/runs/{run_id}/coverage`: kanal kapsamı; penceredeki ölçülen kanallara göre teşhis edilebilen ve edilemeyen arıza sınıfları, Türkçe gerekçeleriyle. Kayıtlı sonucu değiştirmez.
- `GET /api/v1/feedback`: bir kişinin kapattığı olaylarda teknisyen geri bildiriminin sayımı (`closed`, `confirmed`, `false_alarm`, `other_cause`, `unknown`, `without_feedback`). Her olayın en son kapanışı sayılır; yeniden açılan olay sayımdan çıkar. İncelenecek bulgu olmadığı için açılışta kapatılan olaylar `auto_closed` içinde ayrı sayılır ve `closed`a girmez (uygulama 0.25.0).
- `POST /api/v1/analyses`: açık JSON girdisini analiz edip kaydeder. Saha ekipmanına (`source: "site"`) sentetik pencere gönderilirse 422 döner.
- `POST /api/v1/analyses/scenario`: sentetik senaryo üretir, analiz edip kaydeder. Yalnız sentetik ekipmanda çalışır; saha ekipmanında 422 döner (akış deneyi de öyle). İsteğe bağlı `start` 2000–2099 yılları (UTC) arasında olmalıdır; dışındaki değer 422 `INVALID_REQUEST` döner (uygulama 0.26.1; önceden takvimin uçlarında 500 veriyordu). Akış deneyinde de aynı sınır vardır. `seed` akıştaki gibi −(2^53 − 1) ile 2^53 − 1 arasında olmalıdır (uygulama 0.27.0); panel JSON sayılarını JavaScript sayısı olarak okur ve daha büyük tamsayıyı yuvarlar.
- `POST /api/v1/analyses/stream`: dinamik fiziksel senaryoya aktarım profili uygular; kabul edilen pencereyi analiz edip reçete ve aktarım iziyle kaydeder.
- `POST /api/v1/analyses/csv`: panelden yüklenen CSV metnini `canovatwin-dataset` doğrulayıcısından geçirir, son `count` (3–600) satırı `declared_external` kökenli pencere olarak analiz edip kaydeder. Gövde: `asset_id` (yapılandırılmış saha ekipmanı; uygulama 0.25.0'dan beri varsayılan `site-upload-01`, "Saha verisi (yüklenen)"; yapılandırmada olmayan ekipman ve uygulama 0.26.1'den beri sentetik ünite 422 `CSV_REJECTED`), `csv` (en fazla 1 MB), `timestamp_column`, `channels` (kanal → `{column, unit}`), `expected_interval_s` (varsayılan 1), `count` (varsayılan 600), `delimiter` (`,` veya `;`, varsayılan `,`), `decimal` (`.` veya `,`, varsayılan `.`; ayırıcıyla aynı olamaz, virgül ondalıkta nokta reddedilir), `timezone` (isteğe bağlı IANA adı, ör. `Europe/Istanbul`: ofseti olmayan zaman damgaları bu dilimde okunur; ofsetli zamanlar ofsetini korur) ve `file_name` (isteğe bağlı; klasör kısmı ve uygulama 0.27.0'dan beri yön denetim karakterleri, ör. U+202E, atılır; yalnız dosya adı saklanır, geriye bir şey kalmazsa ad saklanmaz). Eşlenmeyen kanallar ölçülmüyor diye bildirilir. Son satırı sunucu saatinden 5 dakikadan fazla ileride olan dosya reddedilir ve kaydedilmez (uygulama 0.26.1); satırlar kesin artan zamanlı olduğu için bu bütün dosya için geçerlidir. Doğrulama hatası 422 `CSV_REJECTED` ile döner; `message` Türkçedir ve dosya satır numarasını verir (başlık 1. satır). Noktalı virgüllü dosya virgülle gönderilirse ve °C seçili bir sıcaklık sütunu °F gibi okunuyorsa (°F olarak geçerli aralıkta, ortanca 5–45 °C; °C olarak aralık dışı değer var ya da ortanca makul üst sınırın, girişte 45 °C, üstünde) mesaj bunu söyler. Kayıt `upload` alanında dosya adını, dosyadaki satır sayısını (`total_rows`), incelenen satır sayısını (`analyzed_rows`), ayırıcıları ve saat dilimini saklar; olay listesindeki `latest_source_name` son kaydın dosya adıdır (CSV dışı kaynakta `null`).
- `POST /api/v1/incidents/{incident_id}/status`: gerekçeli, revizyon kontrollü durum değişimi.
- `POST /api/v1/runs/{run_id}/replay`: saklanan girdilerle yeni çalışma üretir.

Liste yanıtları `items`, `limit`, `offset` içerir. Limit 1–100, offset 0–1.000.000.000 olmalıdır; dışı 422 döner. Toplam kayıt sayısı bu sürümde dönmez; boş sonraki sayfa sayfalamanın bittiğini gösterir.

## İstek sözleşmeleri

Gövde `application/json` olmalıdır. Tarihler saat dilimli ISO 8601 dizgeleridir. Sayısal alanlarda metin/boolean gibi örtük dönüşümler kabul edilmez. Bilinmeyen alan, NaN/sonsuz, geçersiz kaynak ve yanlış şekil reddedilir. Çekirdek sözleşmeler gevşetilmeden JSON sınırında doğrulama yapılır.

Senaryo isteği örneği:

```json
{
  "scenario": "cooling_loss",
  "profile": "mvp12",
  "start": "2026-10-28T00:00:00Z",
  "count": 120,
  "seed": 42,
  "capture_history": true
}
```

`documents` verilmezse mvp12 demo notlarını kullanır. Verilirse en fazla sekiz dokümanlık açık snapshot dizisi kullanılır. `core6` ile doküman gönderilemez. `capture_history`, yalnızca üretilen senaryoda uygun eski kayıtların eklenmesini seçer.

`POST /analyses` gövdesi `{"request": ANALYSIS_REQUEST, "policy": OPTIONAL_POLICY}` biçimindedir. Girdideki araştırma kaynakları korunur; canlı geçmiş veya yeni doküman sessizce eklenmez. Politika verilmezse profilin varsayılanı kullanılır. Kısmi politika verilirse yalnızca açıkça gönderilen alanlar profil varsayılanını değiştirir; örneğin güncellik eşiği ayarı mvp12 bütçesini yanlışlıkla altı ajana düşürmez. HTTP yüzeyi dosya yolu veya PLC bağlantısı kabul etmez.

Durum değişim gövdesi:

```json
{"target": "investigating", "expected_revision": 1, "reason": "Sensör kayıtlarını incelemeye başladım"}
```

Kapatırken teknisyen geri bildirimi zorunludur, başka geçişte verilemez:

```json
{"target": "closed", "expected_revision": 2, "reason": "Fan değiştirildi", "outcome": "confirmed"}
```

`outcome`: `confirmed` (doğru teşhis), `false_alarm` (yanlış alarm), `other_cause` (başka neden), `unknown` (bilinmiyor). Denetim kaydına yazılır; analiz sonucunu, politikayı ve replay'i değiştirmez.

Yeni bir olay, ilk kaydının sonucuna göre açılır (uygulama 0.25.0): engellenen analiz, "inceleme gerekli" ve "veri yetersiz" olayı `open` başlar; "belirti yok" (`clear`) ve ölçülen kanallarda belirti olmayan kısmi kaynak (`insufficient_data` ile `PARTIAL_CLEAR` gözlemi) olayı `closed` başlar. Denetim izindeki `incident_created` olayı `new_status: closed` ve "Analysis window recorded; closed automatically because nothing needs review" gerekçesini taşır. Olay `closed → open` ile yeniden açılabilir. Uygulama 0.25.2'den beri, servisin otomatik kapattığı (kişinin kapatmadığı) bir olaya yeniden oynatma olmayan ve bakılması gereken bir sonuç gelirse olay kendiliğinden `open` olur. Denetim izine aynı `run_id` ile `status_changed` (`closed → open`) ve "A later analysis needs review; reopened automatically" gerekçesi yazılır; revizyon iki artar (kayıt ve durum değişikliği). Bu, olay kimliğine girmeyen bir ayar (ör. ekipmanın `temperature_resolution_c` veya `capacity_use_ratio` değeri) değişip aynı pencere yeniden analiz edildiğinde olur. Kişinin kapattığı olay kapalı kalır; replay durumu hiç değiştirmez. Önceki sürümlerde açılmış olaylar olduğu gibi kalır.

Son revizyon GET özetinden alınır. Yeni analiz veya başka karar revizyonu değiştirmişse 409 döner; güncel özet yeniden okunmalıdır. `open → investigating → closed`, `investigating → open` ve `closed → open` geçişleri desteklenir.

Replay boş gövde veya `{}` kabul eder. Kaydedilmiş girdi/politika kullanılır; eski kayıt korunur. Motor 0.12.0, kendi kayıtlarını ve motor 0.11.0, 0.10.0, 0.9.0, 0.8.0, 0.7.0 ile 0.6.1 kayıtlarını yeniden oynatır; eski kayıtlarda sonradan eklenen kurallar kapalı çalışır (0.11.0 ve öncesinin kayıtlarında sakin sonucun koşulları, 0.10.0 ve öncesinin kayıtlarında ayrıca kısmi kaynakta "ölçülen kanallarda belirti yok" sonucu, 0.9.0 ve öncesinin kayıtlarında ayrıca eksik kanallı kaynakta ölçülen kanal anormalliği, 0.8.0 kayıtlarında ayrıca bildirilen sensör çözünürlüğü, 0.7.0 kayıtlarında ayrıca ölçüm adımına bağlı donma şartı, 0.6.1 kayıtlarında ayrıca donmuş sensör ve kapasite kuralları), sonuç birebir aynıdır. Daha eski motor kayıtları için replay 409 verir; kaydı okumak mümkündür.

Ekipman yapılandırmasındaki `analysis` bloğu (soğutma kapasitesi, sensör çözünürlüğü, temel eşikler; bkz. [USAGE.md](USAGE.md)) o ekipmanın analizlerinde motor varsayılanının yerine geçer. İstekte açıkça gönderilen politika alanları bunun da üstündedir. Kullanılan politika her kayıtta saklanır; replay onu kullanır.

## Sonuç ve hata anlamı

Rapor durumu üç değerden biridir: `clear`, `needs_review`, `insufficient_data`. Motor 0.11.0'da, 11 kanalın hepsini ölçmeyen bir kaynakta ölçülen kanallardaki kurallar hiçbir şey bulmazsa durum `insufficient_data` kalır (tam teşhis yapılmadı), ama rapor ilk gözlem olarak `PARTIAL_CLEAR` taşır ve özeti "Ölçülen kanallarda belirti yok (kısmi kapsam)" diye başlar. Panel bunu sakin, ayrı bir sonuç olarak gösterir. Bu bir arıza yokluğu kanıtı değildir: ölçülmeyen taraftaki ve küçük arızalar görünmeyebilir ([THESIS_CONCLUSION.md](THESIS_CONCLUSION.md) bölüm 3).

Motor 0.12.0'da sakin sonucun koşulları vardır (sistem denetimi). 60 saniyeden kısa ya da 30 örnekten az pencere `clear` veya `PARTIAL_CLEAR` almaz; durum `insufficient_data` olur ve rapor `CALM_WINDOW_TOO_SHORT` gözlemini taşır. Bu not yalnız sakin sonucun mümkün olduğu pencerelere eklenir; anormallik ne kadar kısa pencerede olursa olsun bildirilir. Referans sensörü olmayan kısmi kaynakta giriş sıcaklığı, besleme havası değişirken 60 saniye aynı kalırsa `QUALITY_INLET_UNCHANGED_S`, bütün pencerede tek değer gösterirse `QUALITY_INLET_CONSTANT_S` verilir. Ölçülen kanallarda giriş 5 °C'nin altına inerse `MEASURED_LOW_TEMPERATURE`, dönüş ile besleme arasındaki fark ortalama 1 °C'nin altında kalırsa `MEASURED_LOW_AIR_DELTA` verilir (`needs_review`, neden adayı yok). Eşikler politikadadır (`min_clear_span_s`, `min_clear_samples`, `inlet_without_reference`, `low_inlet_c`, `min_air_delta_c`) ve olay kimliğine girmez.

Motor 0.13.0'da 12 saatten uzun pencere de `clear` veya `PARTIAL_CLEAR` almaz (sistem denetimi bulgu 11); durum `insufficient_data` olur ve rapor `CALM_WINDOW_TOO_LONG` gözlemini taşır. Artış kuralı pencerenin ilk ve son üçte birini karşılaştırdığı için günlerce süren bir pencerede kısa bir değişiklik ortalamada kaybolur. Anormallik yine bildirilir. Sınır politikadadır (`max_clear_span_s`, 43.200 s) ve olay kimliğine girmez; motor 0.12.0 kayıtları sınır kapalı olarak yeniden oynatılır.

Analiz veya replay kaydı oluşturulduğunda HTTP 201 döner. Bu, fiziksel arızanın doğrulandığı veya analizin mutlaka tamamlandığı anlamına gelmez. `result.status` ayrıca incelenmelidir: kontrollü bütçe/kanıt engeli olan çalışma da tanı amacıyla kaydedilebilir. Replay için `matches` ve `differences` alanları sonuç karşılaştırmasını gösterir.

Uygulama hataları `request_id` ve `error` içerir. `error` içinde sabit kod, güvenli mesaj ve gerekirse alan sorunları bulunur. Ham istek, anahtar ve SQL metni hataya eklenmez. Yanıtlarda `X-Request-ID`, `Cache-Control: no-store` ve `nosniff` başlığı vardır.

Önemli HTTP durumları: 400 bozuk HTTP başlığı, 401 kimlik doğrulama, 403 yazma izni, 404 bulunamadı, 409 revizyon/geçiş/motor uyuşmazlığı, 413 büyük gövde, 415 yanlış içerik türü, 422 geçersiz sözleşme, 500 beklenmeyen hata, 503 depo kullanılamıyor. Kilitli depo için `Retry-After: 1` verilir. CORS preflight yanıtları CORS katmanının protokol yanıtlarıdır.

Gövde sınırı varsayılan ve üst sınır olarak 2 MB'dir; gerçek akan baytlar da kontrol edilir. Yapılandırmada daha küçük sınır seçilebilir. Her işlem kendi iş parçacığında açılıp kapanan SQLite bağlantısını kullanır. Sunucu startup sırasında depoyu doğrular; başka uygulamaya ait veritabanını dönüştürmez.

## Tarayıcı paneline hazırlık

`allowed_origins` varsayılan boş: CORS kapalıdır. Gelecek yerel panel için yapılandırmaya tam kaynak adresleri eklenebilir, örneğin `http://localhost:5173`. Joker, yol, kullanıcı bilgisi ve kontrol karakteri kabul edilmez. Çerez kimlik doğrulaması kullanılmaz; izinli tarayıcı isteği Authorization başlığını gönderir.

Bu sprint React ekranı, kişisel hesap/oturum sistemi, uzak dağıtım, TLS, görev kuyruğu veya üretim ölçeğinde hız sınırlama sağlamaz. Büyük ölçek veya şirket ağı kullanımı bu yerel prototip doğrulamasından çıkarılamaz.

## Doğrulama

```sh
.venv/bin/python scripts/check.py
.venv/bin/python scripts/smoke_api.py
```

İlk komut ağsız birim/entegrasyon testlerini çalıştırır. İkinci komut gerçek loopback HTTP gerektirir; geçici sunucu, yapılandırma ve veritabanı oluşturur, sonunda hepsini kapatıp temizler. Anahtarlar çıktıya yazılmaz.

## Yerel panel ve oturum — Sprint 5

`GET /api/v1/session`, geçerli anahtarın `role` ve `actor` bilgisini döndürür. Diğer korumalı uçlarla aynı kimlik doğrulamasını kullanır. Panel `/panel/` adresinden açılır; HTML kabuğu herkese açık, tüm veri ve yazma işlemleri korumalıdır. `/panel/assets/` yalnızca izinli derlenmiş dosyaları sunar. Ayrıntılar `PANEL.md` içinde. Motor 0.4.0 korunmuştur.

## Dinamik senaryo üretimi (0.7.0)

`POST /api/v1/analyses/scenario` gövdesine isteğe bağlı `conditions` eklenebilir: `{"workload":"cyclic","baseline_load_kw":4.2,"ambient_c":30,"fan_response_s":6}`. İş yükleri `steady/cyclic/batch`, yük 2–8 kW, ortam 18–40 °C, fan zaman sabiti 1–20 sn. Alan verilmez/null ise referans üretici korunur.

Yanıttaki isteğe bağlı `generation`, deney parametrelerini ajan girdilerinden ayrı saklar. Eski kayıtlar null olarak okunur. Replay metadatayı korur ve saklanmış ölçümleri kullanır. Ayrıntılar `SIMULATION.md` içinde.
