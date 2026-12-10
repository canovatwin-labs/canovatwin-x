# Güvenlik politikası

## Desteklenen kapsam

0.27.x araştırma prototipi yalnızca tek kullanıcılı yerel kullanım içindir:
sentetik veriyle ve kullanıcının kendi bilgisayarında yüklediği CSV dosyalarıyla.
API yalnızca `127.0.0.1` üzerinde dinler. İnternete veya tesis ağına açık üretim
servisi olarak doğrulanmamıştır. Gerçek PLC adaptörü ve fiziksel komut yürütme
bulunmaz. İşletim sistemi süreç izolasyonu, SSO, istek hızı sınırı ve tesis
güvenlik değerlendirmesi tamamlanmış özellikler değildir.

## Yerel API'nin korumaları

- Okuyucu ve yazıcı için iki ayrı anahtar vardır. Anahtarlar 32 bayt rastgele
  üretilir ve sabit zamanlı karşılaştırılır. Sorgu dizesinden gelen anahtar kabul
  edilmez.
- `Host` başlığı `127.0.0.1` veya `localhost` olmayan istek `400 INVALID_HOST`
  alır. Bu, yabancı bir alan adını bu makineye yönlendiren sayfaya (DNS rebinding)
  karşıdır.
- Yapılandırma dosyası `0600` izniyle ve var olan dosyanın üzerine yazmadan
  oluşturulur. Yeni geçmiş veritabanı da `0600` ile oluşur. 0.23.1'den önce
  oluşturulmuş bir veritabanının izni değiştirilmez; onu elle daraltın:
  `chmod 600 history.sqlite3`.
- İstek gövdeleri en fazla 2 MB olabilir ve yalnızca `application/json` kabul
  edilir. Bilinmeyen alanlar ve NaN reddedilir. CSV en fazla 1 MB ve 100.000
  satırdır. Sayfalamada `limit` 1–100, `offset` 0–1.000.000.000 aralığındadır.
  Senaryo ve akış `start` değeri 2000–2099 yılları (UTC) arasındadır; `seed`
  ±(2^53 − 1) aralığındadır. Son satırı
  sunucu saatinden 5 dakikadan fazla ileride olan CSV ve sentetik üniteye CSV
  reddedilir. Yüklenen dosyanın adından klasör kısmı
  ve yön denetim karakterleri (U+202E gibi) atılır; panel adı metin olarak gösterir.
- Bir analizin süre bütçesi duvar saatiyle 5 saniyedir. Aşılırsa rapor yerine
  `DEADLINE_EXCEEDED` engeli döner. 600 örneklik 66 analizde en yavaşı 25,9 ms sürdü
  (10 Aralık 2026, geliştirme makinesi).
- Yanıtlar `Cache-Control: no-store` ve `nosniff` başlıklarını taşır. Hata
  gövdeleri iç ayrıntı vermez, sunucu adı yazılmaz ve erişim günlüğü kapalıdır.
- Panelin içerik güvenliği politikası `default-src 'none'` ile başlar. Panel
  başka bir sayfanın çerçevesine alınamaz ve Referer göndermez. Demo anahtarı URL
  parçasında gelir; sunucuya gitmez, adres çubuğundan silinir ve yalnızca bellekte
  tutulur.
- CORS varsayılan olarak kapalıdır. Açılırsa yalnızca tam yazılmış kökenlere
  izin verilir ve kimlik bilgisi taşınmaz.
- Model dosyası JSON'dur. Pickle ya da kod yükleme yoktur.

## Son denetim (5 Aralık 2026, 0.23.1)

- `pip-audit` 82 kilitli paketi, `npm audit` panel bağımlılıklarını taradı;
  bilinen açık bulunmadı.
- `ruff --select S` (bandit kuralları) 92 uyarı verdi. Hepsi şu türlerden:
  testlerde ve betiklerde `assert`, simülasyon tohumu için `random`, sabit
  argümanlı alt süreç, sabit tablo adlı SQL. Düzeltme gerektiren çıkmadı.
- Git geçmişindeki 101 commit tarandı; anahtar örüntüsü veya özel dosya
  bulunmadı. GitHub secret scanning ve Dependabot uyarısı yok.
- Geçici bir yerel API'ye karşı 34 canlı deneme yapıldı:
  - anahtarsız, sahte ve değiştirilmiş anahtar
  - okuyucu anahtarıyla yazma uçları
  - panel dosyalarında dizin aşımı
  - büyük veya geçersiz Content-Length, parça parça gönderilen 2 MB üstü gövde
  - iç içe JSON
  - SQL enjeksiyonu biçimli parametreler
  - CSV'de formül, NaN ve sonsuz değerler
  - yabancı köken ve yabancı `Host`
- Bulunan ve düzeltilenler:
  - Çok büyük `offset` değeri 500 hatası veriyordu.
  - Takvimin uçlarındaki `start` değeri (9999 ve 0001 yılı) 500 hatası veriyordu
    (10 Aralık sistem denetimi; uygulama 0.26.1).
  - Yabancı `Host` başlıklı istekler yanıtlanıyordu.
  - Yeni veritabanı `0644` izniyle oluşuyordu.
  - Sunucu yanıtlarında `uvicorn` adı görünüyordu.
  - Arşivdeki bir sprint raporunda yerel klasör yolu vardı. Güncel ağaçtan
    kaldırıldı, git geçmişinde durmaya devam eder.
- Denetlenmeyenler: GitHub code scanning uyarıları (ek yetki gerektirir),
  bağımsız bir sızma testi, çok kullanıcılı veya ağa açık kurulum.

## Açık bildirme

Bir açık, sızmış anahtar veya gerçek veri fark ederseniz içeriği issue, PR,
commit veya ekran görüntüsüne koymayın. Önce organizasyon sahibi `mirackeser`
ile mevcut özel iletişim kanalınızdan temas kurun. Özel güvenlik bildirimi
GitHub üzerinde etkinse Security → Report a vulnerability kullanılabilir;
bu dosyanın varlığı o özelliğin etkin olduğunu göstermez.

Etkilenen sürümü, tekrar üretme adımlarını ve beklenen/gerçekleşen davranışı
gizli değerleri çıkartarak bildirin. Değerlendirme tamamlanmadan yayımlamayın.

## Sızıntı müdahalesi

1. Gerçek bir anahtar sızmışsa ilgili hizmette iptal edin/yenileyin.
2. Erişim ve kullanım kayıtlarını kontrol edip etkiyi belirleyin.
3. İçeriği güncel ağaçtan kaldırın; geçmişte bulunuyorsa koordineli geçmiş
   temizliği planlayın. Dosyayı son committen silmek eski commitleri temizlemez.
4. Taramayı tekrar çalıştırın ve sonucu özel olarak kaydedin.

## Geliştirme önlemleri

İki aşamalı doğrulama, kişiye özel erişim, en az yetki, korumalı ana dal,
kilitli bağımlılıklar, salt okuma izinli CI ve PR incelemesi hedef düzendir.
Bağımlılık taraması ve gizli bilgi taraması bilinen örüntülerle sınırlıdır;
başarılı testler veya boş tarama raporu güvenlik garantisi değildir.

Depo public ve MIT lisanslıdır. Yalnızca paylaşılabilir kaynak kodu, belgeler
ve sentetik örnekler yayımlanır; şirket verisi veya erişim bilgisi için bu
depo kullanılmaz. Secret scanning ve push protection açık tutulmalıdır.
