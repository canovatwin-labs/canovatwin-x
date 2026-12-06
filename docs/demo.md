# 5 dakikalık demo: fan performans kaybı

> **Önce bunu söyleyin.** Bu demodaki bütün ölçümler dijital ikizin ürettiği
> **sentetik veridir**. Arıza sınıflandırıcısı simülasyon verisiyle eğitildi. Sonuçlar
> **gerçek bina veya veri merkezi verisiyle doğrulanmadı**: halka açık LBNL bina
> verisinde yöntem 44 arızalı günün 0'ında teşhis üretebildi, çünkü bu tesisler gereken
> kanalları ölçmüyor ([THESIS_CONCLUSION.md](THESIS_CONCLUSION.md),
> [PUBLIC_DATA_LBNL_AFDD.md](PUBLIC_DATA_LBNL_AFDD.md)). Ekrandaki olasılıklar ve model
> hataları saha doğruluğu değildir; güven düzeyleri kalibre edilmedi.

Aşağıdaki değerler 5 Aralık 2026'da temiz bir kurulumda, uygulama 0.23.0 / motor 0.9.0
ile bu adımlar izlenerek ölçüldü (1366×800 ekran, başsız Chrome). Aynı tohumla sayılar aynı çıkar; yalnızca saatler
değişir.

## Hazırlık (bir kez, yaklaşık 1 dakika)

Terminalde `canovatwin-x` klasöründe:

```sh
uv sync --locked --extra dev --no-editable
mv .local/demo .local/demo-eski   # yalnızca daha önce demo çalıştırdıysanız
.venv/bin/canovatwin-api demo
```

- Eski demo kayıtları korunur ve yeni örnek eklenmez; eski bir sürümün demosu ikinci
  üniteyi boş bırakır. Bu yüzden önceki demo klasörünü kenara alın. İlk kurulumda
  `.local/demo` yoktur; bu satırı atlayın.

- `demo`, `.local/demo/` altında ayrı bir yapılandırma ve veritabanı kurar, beş örnek
  analiz kaydeder ve paneli yazma yetkili oturumla tarayıcıda açar. `synthetic-unit-01`
  için normal, sensör kaybı, soğutma kaybı ve fan performans kaybı; `synthetic-unit-02`
  için kesikli yükte (6 kW) bir normal çalışma kaydı.
- Terminalde yazan bağlantı demo anahtarını içerir. Yalnızca kendi bilgisayarınızda
  kullanın; sunuma, ekran görüntüsüne veya belgeye koymayın. Panel anahtarı açılır açılmaz
  adres çubuğundan siler.
- Sayfa yenilenirse oturum kapanır; terminaldeki bağlantıyı yeniden açın.

## Akış

### 0:00 – 0:30 · Operasyon merkezi

İlk açılan ekran budur; yalnızca iki blok vardır. Gösterin:

- **Ekipman filosu:** "3 ekipman · 5 kayıtlı analiz". `synthetic-unit-01` ve
  `synthetic-unit-02` sanal ünitelerdir; ikisinin de kaydı vardır. "Saha verisi
  (yüklenen)" panelden yüklenen dosyaların ekipmanıdır; demoda kaydı yoktur.
- **Son olaylar:** "Son 5 olay · 3 açık veya inceleniyor · 2 kapalı". Her satırda olası
  neden yazar: Fan performans kaybı, Soğutma kaybı, Eksik sensör verisi, Arıza bulunmadı
  (iki kez). "Arıza bulunmadı" olayları otomatik kapanmıştır. Söyleyin: "Bunlar sentetik
  pilot kayıtlarıdır; gerçek tesise bağlı değil."

**Olay incelemeleri** sayfası doğrudan inceleme kuyruğuyla açılır ve yalnız inceleme
bekleyen 3 olayı gösterir; aynı bilgi "Olası neden" sütunundadır. Belirti bulunmayan iki
sonuç otomatik kapandı; "Tüm durumlar" seçilince "Otomatik · incelenecek bulgu yok"
notuyla görünürler. Kuyruğun altındaki **Teknisyen geri bildirimi** kartında "Otomatik
kapanan" 2, diğer sayılar 0'dır, çünkü bir kişinin kapattığı olay yoktur. Söyleyin: "Teknisyen olayı kapatırken
doğru teşhis, yanlış alarm, başka neden veya bilinmiyor seçer; burada sayılır, analizi
değiştirmez." **Ajan kataloğu** sol menünün en altında, "TEKNİK" başlığı altındadır.

### 0:30 – 1:00 · Yeni analiz

Sol menüden **Yeni analiz**'e tıklayın. Sayfanın üstünde dosyaların kaydedileceği saha
ekipmanı ("Saha verisi (yüklenen)") ve analiz ayarları, altında **CSV dosyasından analiz**
kartı vardır; sınırlar kartta yazar. Demoda kullanmayın, yalnız gösterin. **Sentetik senaryo** kartına kaydırın. Form zaten bu
senaryoya ayarlıdır; hiçbir alanı değiştirmeyin:

| Alan | Değer |
|---|---|
| Sentetik ünite | `synthetic-unit-01` |
| Simülasyon modeli | Dinamik işletim · Gecikme ve değişken yük |
| Senaryo | Fan performans kaybı |
| Uzman profili | mvp12 · 12 uygulanmış uzman |
| Örnek sayısı | 360 (6 dakikalık pencere, saniyede bir ölçüm) |
| Rastgelelik tohumu | 42 |

**Analizi başlat ve kaydet**'e tıklayın. Olay ayrıntısı hemen açılır (ölçülen: analiz
isteği 54 ms).

### 1:00 – 2:30 · Özet (ilk ekranda)

Sayfanın üstünde ince bir satır vardır: ekipman, zaman aralığı, "360 ölçüm · Sentetik
ölçüm" ve olay durumu ("Olay Açık"). Hemen altında **Özet** kartı ve **İnceleme gerekli** etiketi
görünür:

- **Ne oldu?** "Sıcaklık pencere boyunca yükseldi, fan geri bildirimi komutu izlemedi ve
  ölçüm örüntüsü normal çalışmadan ayrıştı." Altında tahmini başlangıç saati yazar.
- **Olası neden:** "Fan performans kaybı · Yüksek güven (simülasyonda eğitildi)."
  **Sayısal değer** açılınca: "Model olasılığı > %99 · kalibre edilmedi: yalnız
  simülasyonla eğitildi, sahadaki gerçek olasılık değildir." Altında iki cümlelik bir not
  vardır: "Fan kaybı ile fan komutu/geri bildirim uyumsuzluğu karışabilir. Ayırt etmek
  için fan komutunu kısa süre değiştirip geri bildirimi izleyin." **Ayrıntı**'ya
  tıklayınca açılır: pasif ölçümle bu iki arıza yaklaşık %81 doğrulukla ayrıldı, yüksek
  güven kesinlik değildir, fan adım testinin tamamı ve dijital ikizdeki ölçümü (komutu 60
  sn boyunca 30 puan düşürmek tam şiddette 80/80 ayırdı; yarı şiddette yalnız "değişti
  mi" diye bakmak 80 denemenin 40'ında yanıldı, orantılı okuma 80/80 ayırdı; sahada
  doğrulanmadı).
- **Ne kontrol edilmeli?** "Fan hızını bağımsız ölçün (takometre) ve kayış, rulman, kanat
  kirliliğini kontrol edin; hız komuta göre orantılı düşükse kapasite kaybı doğrulanır."

Aşağı kaydırın, **Neden adayları**:

- "1. Fan performans kaybı", etiketi **Desteklenen aday**, "Güven: Yüksek"; sayı yine
  **Sayısal değer** altında, "kalibre edilmedi" notuyla.
- Eleştiri satırı: "Mevcut ölçümler adayı destekliyor; kesin fiziksel arıza doğrulaması
  yok."

Söyleyin: "Yüksek güven, simülasyonda eğitilmiş modelin kalibre edilmemiş
olasılığıdır; gerçek tesiste bu doğruluk ölçülmedi. Fan arızalarını ayırmak için
ekrandaki kısa fan testi gerekir; ikizde işe yaradı, sahada denenmedi."

### 2:30 – 3:30 · Grafik ve hesaplar

- **Sıcaklık seyri** grafiğinde iki dikey çizgi vardır. Kesikli çizgi, sentetik
  senaryonun arızayı başlattığı andır: pencerenin 120. saniyesi. Düz çizgi, telemetriden
  tahmin edilen başlangıçtır: bu örnekte yaklaşık 11 saniye sonra.
- **Model değerlendirmesi** bölümünü açın. MAE 0,378 °C, RMSE 0,464 °C, kıyas ("sıcaklık
  ilk değerinde kalsaydı") 1,745 °C, yeterlilik "Uygun". Sentetik tesisin parametreleri
  modelden farklıdır, ama bu yine de saha doğruluğu değildir; kart da bunu yazar.
- **Kanal kapsamı** bölümünü açın: "Bu pencerede 11/11 kanal ölçülüyor." Bütün arıza
  sınıfları teşhis edilebilir; teşhis edilemeyen sınıf yok. Gerçek bina verisinde bu
  liste 3–5/11 kanalla yalnız iki veri kalitesi sınıfına iner.
- **What-if hesapları** bölümünü açın. "Fan komutu yeniden izlenirse" son sıcaklık
  23,74 °C, temele göre 2,46 °C azalma. Bu varsayımsal bir hesaptır ve ekipmana
  uygulanmaz.

### 3:30 – 4:15 · Telemetri ve kanıtlar

- **Telemetri** sekmesi: son ölçüme dayalı sanal tesis şeması ve ölçüm grafikleri. Fan
  komutu ile geri bildiriminin ayrıştığını burada gösterin. Özet kartı bu sekmede de üstte
  kalır.
- **Kanıtlar** sekmesi (45): her adayın dayandığı, ham ölçümden yeniden hesaplanan
  değerler.
- **Ajan izi** sekmesi: hangi uzmanın hangi adımı çalıştırdığı.

### 4:15 – 5:00 · PDF

Özet kartında **PDF olarak kaydet**'e tıklayın. Başka bir sekmedeyseniz önce Rapor
sekmesine geçer. Tarayıcının yazdırma penceresinde hedef olarak "PDF olarak kaydet"i
seçin. A4 ve varsayılan kenar boşluklarıyla çıktı 5 sayfadır. İlk sayfada özet vardır (sayısal
değer, fan notu ve açılmış ayrıntısı dahil). Sıcaklık grafiği ve neden adayları ikinci
sayfadadır; 0.22.0'da grafik ilk sayfadaydı, bu sürümde uzayan özet onu ikinci sayfaya
itti. Katlanmış bütün bölümler (kanal kapsamı dahil) ve sınırlar notu açık basılır.

## Yazma yetkisi yoksa

Panel salt okunur anahtarla açıldıysa yeni analiz başlatılamaz. **Olay incelemeleri**
listesinden demonun kaydettiği fan performans kaybı olayını açın (tohum 45). Aynı
ekranlar, aynı güven düzeyi ve aynı fan notu görünür; sayılar biraz farklıdır: MAE 0,402 °C, RMSE 0,485 °C,
kıyas 1,709 °C, what-if 23,69 °C ve 2,44 °C azalma.

## Söylenebilir ve söylenemez

Söylenebilir:

- Akış sentetik ikizde arızayı buldu, adayı ölçümden hesaplanan kanıta bağladı ve önce
  neyin kontrol edileceğini söyledi.

Söylenemez:

- "Sistem gerçek tesiste fan arızasını %99 doğrulukla bulur." Saha doğruluğu ölçülmedi;
  olasılıklar kalibre edilmedi.
- "Fan kaybı ile fan uyumsuzluğu güvenilir biçimde ayrılır." Sentetik testte bu iki
  sınıfın isabeti yaklaşık %81'dir.

## Kapatma

Terminalde `Ctrl+C` ile sunucuyu durdurun. Demo verisi `.local/demo/` altında kalır;
sonraki `demo` çalıştırması bu kayıtları korur ve yeni örnek eklemez.
