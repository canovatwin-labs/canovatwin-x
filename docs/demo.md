# 5 dakikalık demo: fan performans kaybı

> **Önce bunu söyleyin.** Bu demodaki bütün ölçümler dijital ikizin ürettiği
> **sentetik veridir**. Arıza sınıflandırıcısı simülasyon verisiyle eğitildi. Sonuçlar
> **gerçek bina veya veri merkezi verisiyle doğrulanmadı**: halka açık LBNL bina
> verisinde yöntem 44 arızalı günün 0'ında teşhis üretebildi, çünkü bu tesisler gereken
> kanalları ölçmüyor ([THESIS_CONCLUSION.md](THESIS_CONCLUSION.md),
> [PUBLIC_DATA_LBNL_AFDD.md](PUBLIC_DATA_LBNL_AFDD.md)). Ekrandaki olasılıklar ve model
> hataları saha doğruluğu değildir.

Aşağıdaki değerler 5 Aralık 2026'da temiz bir kurulumda, uygulama 0.21.0 / motor 0.7.0
ile bu adımlar izlenerek ölçüldü. Aynı tohumla sayılar aynı çıkar; yalnızca saatler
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

- **Ekipman filosu:** "2 ekipman · 5 kayıtlı analiz". `synthetic-unit-01` ve
  `synthetic-unit-02` sanal ünitelerdir; ikisinin de kaydı vardır.
- **Son olaylar:** "Son 5 olay · 5 açık veya inceleniyor · 0 kapalı". Her satırda olası
  neden yazar: Fan performans kaybı, Soğutma kaybı, Eksik sensör verisi, Arıza bulunmadı
  (iki kez). Söyleyin: "Bunlar sentetik pilot kayıtlarıdır; gerçek tesise bağlı değil."

**Olay incelemeleri** listesinde de aynı bilgi "Olası neden" sütunundadır.

### 0:30 – 1:00 · Yeni analiz

Sol menüden **Yeni analiz**'e tıklayın. Form zaten bu senaryoya ayarlıdır; hiçbir alanı
değiştirmeyin:

| Alan | Değer |
|---|---|
| Ekipman | `synthetic-unit-01` |
| Simülasyon modeli | Dinamik işletim · Gecikme ve değişken yük |
| Senaryo | Fan performans kaybı |
| Uzman profili | mvp12 · 12 uygulanmış uzman |
| Örnek sayısı | 360 (6 dakikalık pencere, saniyede bir ölçüm) |
| Rastgelelik tohumu | 42 |

**Analizi başlat ve kaydet**'e tıklayın. Yaklaşık 3 saniye sonra olay ayrıntısı açılır
(ölçülen: 2,6 s).

### 1:00 – 2:30 · Özet (ilk ekranda)

Sayfanın üstünde ince bir satır vardır: ekipman, zaman aralığı, "360 ölçüm · Sentetik
ölçüm" ve olay durumu ("Olay Açık"). Hemen altında **Özet** kartı ve **İnceleme gerekli** etiketi
görünür:

- **Ne oldu?** "Sıcaklık pencere boyunca yükseldi, fan geri bildirimi komutu izlemedi ve
  ölçüm örüntüsü normal çalışmadan ayrıştı." Altında tahmini başlangıç saati yazar.
- **Olası neden:** "Fan performans kaybı · model olasılığı > %99 (simülasyonda
  eğitildi)." Hemen altında bir not vardır: fan performans kaybı ile fan
  komutu/geri bildirim uyumsuzluğu karışabilir; sentetik testte bu iki arıza yaklaşık %81
  doğrulukla ayrıldı; yüksek model olasılığı kesinlik değildir. Not, ayırt edici kontrolü
  de yazar: fan komutunu kısa süre değiştirin (örneğin %60 → %80); geri bildirim komutla
  orantılı değişiyorsa kapasite kaybı, sabit kalıyorsa sürücü/geri bildirim uyumsuzluğu
  daha olasıdır.
- **Ne kontrol edilmeli?** "Fan hızını bağımsız ölçün (takometre) ve kayış, rulman, kanat
  kirliliğini kontrol edin; hız komuta göre orantılı düşükse kapasite kaybı doğrulanır."

Aşağı kaydırın, **Neden adayları**:

- "1. Fan performans kaybı", etiketi **Desteklenen aday**, olasılık çubuğu "> %99".
- Eleştiri satırı: "Mevcut ölçümler adayı destekliyor; kesin fiziksel arıza doğrulaması
  yok."

Söyleyin: "> %99, simülasyonda eğitilmiş modelin olasılığıdır; gerçek tesiste bu
doğruluk ölçülmedi. Fan arızalarını ayırmak için ekrandaki kısa fan testi gerekir."

### 2:30 – 3:30 · Grafik ve hesaplar

- **Sıcaklık seyri** grafiğinde iki dikey çizgi vardır. Kesikli çizgi, sentetik
  senaryonun arızayı başlattığı andır: pencerenin 120. saniyesi. Düz çizgi, telemetriden
  tahmin edilen başlangıçtır: bu örnekte yaklaşık 11 saniye sonra.
- **Model değerlendirmesi** bölümünü açın. MAE 0,378 °C, RMSE 0,464 °C, kıyas ("sıcaklık
  ilk değerinde kalsaydı") 1,745 °C, yeterlilik "Uygun". Sentetik tesisin parametreleri
  modelden farklıdır, ama bu yine de saha doğruluğu değildir; kart da bunu yazar.
- **What-if hesapları** bölümünü açın. "Fan komutu yeniden izlenirse" son sıcaklık
  23,74 °C, temele göre 2,46 °C azalma. Bu varsayımsal bir hesaptır ve ekipmana
  uygulanmaz.

### 3:30 – 4:15 · Telemetri ve kanıtlar

- **Telemetri** sekmesi: son ölçüme dayalı sanal tesis şeması ve ölçüm grafikleri. Fan
  komutu ile geri bildiriminin ayrıştığını burada gösterin. Özet kartı bu sekmede de üstte
  kalır.
- **Kanıtlar** sekmesi (44): her adayın dayandığı, ham ölçümden yeniden hesaplanan
  değerler.
- **Ajan izi** sekmesi: hangi uzmanın hangi adımı çalıştırdığı.

### 4:15 – 5:00 · PDF

Özet kartında **PDF olarak kaydet**'e tıklayın. Başka bir sekmedeyseniz önce Rapor
sekmesine geçer. Tarayıcının yazdırma penceresinde hedef olarak "PDF olarak kaydet"i
seçin. A4 ve varsayılan kenar boşluklarıyla çıktı 4 sayfadır. Özet (fan notu dahil) ve
sıcaklık grafiği ilk sayfadadır; katlanmış bütün bölümler ve sınırlar notu açık basılır.

## Yazma yetkisi yoksa

Panel salt okunur anahtarla açıldıysa yeni analiz başlatılamaz. **Olay incelemeleri**
listesinden demonun kaydettiği fan performans kaybı olayını açın (tohum 45). Aynı
ekranlar ve aynı fan notu görünür; sayılar biraz farklıdır: MAE 0,402 °C, RMSE 0,485 °C,
kıyas 1,709 °C, what-if 23,69 °C ve 2,44 °C azalma.

## Söylenebilir ve söylenemez

Söylenebilir:

- Akış sentetik ikizde arızayı buldu, adayı ölçümden hesaplanan kanıta bağladı ve önce
  neyin kontrol edileceğini söyledi.

Söylenemez:

- "Sistem gerçek tesiste fan arızasını %99 doğrulukla bulur." Saha doğruluğu ölçülmedi.
- "Fan kaybı ile fan uyumsuzluğu güvenilir biçimde ayrılır." Sentetik testte bu iki
  sınıfın isabeti yaklaşık %81'dir.

## Kapatma

Terminalde `Ctrl+C` ile sunucuyu durdurun. Demo verisi `.local/demo/` altında kalır;
sonraki `demo` çalıştırması bu kayıtları korur ve yeni örnek eklemez.
