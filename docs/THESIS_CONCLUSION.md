# Tez için sonuç

4 Aralık 2026 · Motor 0.6.1 · Sınıflandırıcı `fault-signature-v2`

CanovaTwin X, veri merkezi soğutmasındaki arızalar için çok uzmanlı, kanıt izli bir
inceleme akışıdır. Bütün eğitim ve testler **dijital ikizle üretilmiş sentetik veriyle**
yapıldı. Tek gerçek veri denemesi halka açık bina klima verisidir ve aşağıda ayrı
raporlanmıştır. Sentetik sonuçlar saha başarısı değildir.

## 1. Sentetik test sonuçları

Kaynak: [training/fault-signature-v2.md](training/fault-signature-v2.md). Test kümesi
4.000 penceredir. Tohumları eğitim kümesinden ayrıdır, ama aynı ikiz ailesinden
üretilmiştir. Eşikler ve model seçimi bu kümeyi görmedi.

| Ölçüm (test, 4.000 pencere) | Değer | %95 Wilson aralığı |
|---|---|---|
| İlk tahmin doğru (top-1) | %94,8 | %94,1–%95,5 |
| İlk iki tahminde doğru (top-2) | %99,7 | — |
| Arıza kümesi macro F1 | %95,2 | — |
| Alarm recall | %99,0 | — |
| Yanlış alarm (normal pencereler) | 8/454 = %1,8 | %0,9–%3,4 |

22 vakalık uçtan uca değerlendirmede ([EVALUATION.md](EVALUATION.md)) akış 20 arızanın
20'sinde alarm verdi (aralık 0,84–1,00) ve aday macro F1 1,00 oldu. Eşik yönteminde
aday macro F1 0,715'tir. Bu 1,00 bir **üst sınırdır**: test vakaları eğitim dağılımının
içindedir. İki normal vakada 0/2 yanlış alarm ise yanlış alarm oranı hakkında neredeyse
hiçbir şey söylemez.

## 2. Bilinen sınır: fan kaybı ve fan uyumsuzluğu (yaklaşık %81)

Test kümesinde bu iki sınıfın isabeti, fan kaybında %81,2 ve fan uyumsuzluğunda %80,5'tir.
Birlikte 701/867 = **%80,9** eder (aralık %78,1–%83,3). İki sınıftaki 166 hatanın
163'ü birbirleriyle karışmadan gelir: pasif sıcaklık ve fan ölçümü bu iki arızayı
ayırmaya yetmez. Rapor bu yüzden ayırt edici kontrolü ilk sıraya koyar: fan komutunu
kısa süre değiştirip geri bildirimin izleyip izlemediğine bakmak. Bu kontrolün ayırma
başarısı ölçülmedi.

## 3. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis

Kaynak: [PUBLIC_DATA_LBNL_AFDD.md](PUBLIC_DATA_LBNL_AFDD.md) (LBNL AFDD, OpenEI 910,
CC BY 4.0). Veri, dört gerçek klima santrali ve çatı tipi ünitesinden 62 gündür:
44 gün arızalı, 18 gün arızasız.

- Eşik, core6 ve mvp12 yöntemleri **44 arızalı günün 0'ında** teşhis üretti (aralık
  0–0,08). Her gün "veri yetersiz" ile sonuçlandı.
- **Neden:** Bu tesisler, yöntemin ihtiyaç duyduğu kanalları ölçmüyor: IT yükü, fan geri
  bildirimi, soğutma gücü, referans sıcaklık sensörü ve nem. Model bu kanallar olmadan
  uygulanamaz. Sonuç, modelin "yanlış tahmin" etmesinden değil, veri merkezi kanal
  sözleşmesinin bina santrali ölçümleriyle örtüşmemesinden gelir.
- Gerçek veri, sentetik testlerde görünmeyen bir kusuru ortaya çıkardı: ölçülmeyen kanal
  "sensör kaybı" sayılıyordu. Düzeltmeden sonra yanlış sensör kaybı adayı 62 günden 1
  güne indi; kalan gün gerçek bir 27 dakikalık veri kesintisidir.
- Betimsel kontrol: soğutmayı kesen arıza (vana tam kapalı) sıcaklıkta açıkça görünür.
  Kontrolörün telafi ettiği arızalar (kaçak, damper sıkışması) neredeyse iz bırakmaz.

## 4. Savunulabilir ve savunulamaz iddialar

Savunulabilir:

- Akış, sentetik ikizde alarmı kaçırmaz. Öğrenilmiş imza, aday sıralamasını kural
  tabanlı yönteme göre belirgin biçimde iyileştirir.
- Her aday ham ölçümden yeniden hesaplanan kanıta bağlıdır. Veri yetersizse sistem
  teşhis uydurmaz, çekimser kalır.

Savunulamaz:

- "Sistem gerçek tesiste %95 doğrulukla arıza bulur." Saha doğruluğu hiç ölçülmedi.
- "Fan kaybı ile fan uyumsuzluğu güvenilir biçimde ayrılır." İsabet yaklaşık %81'dir.
- Komut satırının referans üretecindeki küçük model hatası bir doğrulama değildir. O
  üretici modelle aynı denklemi ve parametreleri kullanır; bu değer yalnızca
  öz-tutarlılıktır. Beş arıza senaryosu ve beş tohumla (25 pencere, 120 örnek)
  ortalama MAE şöyledir: referans üreteç 0,020 °C, `dynamic-1.0` 0,000 °C, modelden
  ayrışan `dynamic-1.1` 0,096 °C (en düşük 0,025, en yüksek 0,213). Ölçüm:
  `scripts/experiments/model_error_by_generator.py`. Hiçbiri saha hatası değildir.
- Dış inceleme, 0,5 °C sensör sapmasının yakalanmadığını bildirdi. Bu çalışmada
  yeniden ölçülmedi.

## 5. Sahaya geçmek için gerekenler

1. Hedef tesisin kendi kanalları: en azından IT yükü, fan komutu ve fan geri bildirimi,
   soğutma gücü ve bağımsız bir referans sıcaklık sensörü.
2. Bakım kayıtlarından etiketlenmiş saha pencereleri ve bunlarla yeniden eğitim. Saha
   test kümesinde hedef tutmayan model kurulmaz ([LEARNING.md](LEARNING.md)).
3. Normal işletimde saatlik yanlış alarm ve başlangıç anı tahmin hatasının sahada
   ölçülmesi.
