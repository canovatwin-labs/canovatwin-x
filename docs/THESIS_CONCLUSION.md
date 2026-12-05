# Tez için sonuç

5 Aralık 2026 · Motor 0.7.0 · Sınıflandırıcı `fault-signature-v2`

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

**Zor koşullarda yeniden ölçüm.** Dış inceleme bu karışmanın zor işletim koşullarında ve
geç başlayan arızada büyüdüğünü bildirdi. Koşullar motor 0.7.0 ile, `dynamic-1.1`
üretecinde 360 örneklik pencerelerle yeniden üretildi. Tablo, fan kaybı senaryosunda
ilk sıradaki adayı verir:

| Koşul | Tohum | İlk aday fan kaybı | İlk aday fan uyumsuzluğu | Fan kaybı listede yok |
|---|---|---|---|---|
| Varsayılan (döngüsel yük, 4,2 kW, 30 °C, fan tepkisi 6 s) | 0–29 | 30/30 | 0/30 | 0/30 |
| Toplu iş yükü, 7,5 kW, 39 °C, fan tepkisi 18 s | 0–29 | 5/30 | 25/30 | 14/30 |
| Aynı zor koşul | 42–71 | 9/30 | 21/30 | 10/30 |
| Arıza pencerenin %80'inde başlar (varsayılan koşul) | 0–29 | 0/30 | 30/30 | 17/30 |
| Zor koşul ve %80'de başlangıç | 0–29 | 0/30 | 30/30 | 30/30 |

İnceleme zor koşulda 27/30 bildirdi; burada 21–25/30 çıktı, fark tohum seçiminden
gelir. Geç başlangıçtaki 30/30 aynen üretildi. Hata tek yönlüdür: fan uyumsuzluğu
senaryosu bu beş satırın hepsinde 30/30 doğru kaldı; fan kaybı uyumsuzluk sanılır.
Fan kaybı çoğu zaman aday listesinde hiç yer almadığı için rapordaki ayırt edici kontrol
(yalnız iki aday birlikteyken eklenir) bu çalışmaların çoğunda görünmüyordu. Panelin
özet kartı artık bu iki adaydan biri göründüğünde ikisinin karışabildiğini, sentetik
isabetin yaklaşık %81 olduğunu ve ayırt edici kontrolü yazar. Bu bir doğruluk
düzeltmesi değildir; sınıflandırıcı yeniden eğitilmedi.

## 3. Dış incelemenin diğer bulguları (motor 0.7.0)

Bütün sayılar `scripts/experiments/review_conditions.py` ile yeniden üretilir (sentetik
veri, varsayılan koşul, 360 örnek).

**Küçük sensör sapması yakalanmıyor.** Normal pencerede giriş sıcaklığına 120.
saniyeden sonra sabit sapma eklendi, tohum 0–19:

| Sapma | Sonuç |
|---|---|
| +0,3 °C | 0/20 alarm, 20/20 "belirti yok" |
| +0,5 °C | 0/20 alarm |
| +1,0 °C | 20/20 "inceleme gerekli", ilk aday sensör sapması 20/20 |
| +2,0 °C | 20/20 "inceleme gerekli", ilk aday sensör sapması 20/20 |

İncelemenin 0,5 °C için 0/20 ve 1 °C için 20/20 sonucu aynen doğrulandı. Yakalama
sınırı 0,5 ile 1 °C arasındadır. Üretecin sensör sapması senaryosu en az 1,25 °C sapma
üretir (5 °C × şiddet, şiddet ≥ 0,25); daha küçük sapmalar eğitim dağılımında yoktur.
Bu motor sürümünde değiştirilmedi; bir sınırdır.

**Donmuş sıcaklık sensörü (motor 0.7.0 ile kalite kuralı).** İncelemenin denemesi
(normal pencerede giriş sensörü 30. örnekten sonra sabit) motor 0.6.1'de 20/20 "belirti
yok" verdi; referans sensör için de aynısı. Yeni kural: bir sıcaklık sensörü en az 60 s
aynı değeri gösterirken aynı bölgedeki diğer sensör o sürede en az 0,25 °C değiştiyse
veri kalitesi hatasıdır ve rapor "veri yetersiz" olur. Eşik, 884 normal pencerede
(referans üreteç, `dynamic-1.0` ve `dynamic-1.1`; üç iş yükü, 2–8 kW, 18–40 °C, fan
tepkisi 1–20 s, gürültü 0 ve 0,04 °C; 600 örnek) yanlış alarm ölçülerek seçildi:

- Ham sentetik veride ardışık iki aynı değer hiç yoktur.
- 0,1 °C çözünürlüğe yuvarlanınca sabit kalma 599 s'ye kadar uzar. Yalnız süreye bakan
  bir kural sabit bir odada gerçek sensöre yanlış alarm verirdi.
- Diğer sensörün değişmesi şart koşulunca: 0,2 °C şartında yine 288 s'lik yanlış alarm
  kalır, 0,25 °C şartında 0/884.

Kuralla incelemenin denemesi giriş ve referans sensörü için 20/20 "veri yetersiz" verir.
Sınırlar: bölge sıcaklığı hiç değişmiyorsa donmuş sensör ayırt edilemez (gösterdiği
değer o zaman doğrudur); eşik 0,1 °C veya daha ince çözünürlük için seçildi, 0,2 °C'lik
sensörlerde yanlış alarm verir.

**Kapasite sınırında yük.** İncelemenin 8 kW döngüsel yükte 15/20 "inceleme gerekli,
neden yok" sonucu aynen üretildi. Normal senaryoda üç iş yükü × 5–8 kW (yedi düzey) × 20
tohum = 420 pencerede nedensiz "inceleme gerekli" 108 kez çıktı. Hepsinde son üçte
birdeki BT yükü anma soğutma kapasitesinin (10 kW) en az %72'siydi. Motor 0.7.0 eşiği
%70 seçti ve bu 108 raporun hepsine "Soğutma kapasitesi sınırda" gözlemini ve bir kontrol
adımını ekler. Gözlem kendi başına alarm üretmez, yalnız bulunmuş bir anormalliği
açıklar; bu yüzden hiçbir pencerenin durumu değişmedi.

**Değişmeyenler ve eski kayıtlar.** 22 vakalık uçtan uca değerlendirmenin bütün vaka
sonuçları motor 0.6.1 ile aynıdır; yalnız süreler değişti. Motor 0.6.1 kayıtları bu iki
kural kapalı olarak yeniden oynatılır ve birebir aynı sonucu verir.

## 4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis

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
- Sınıflandırıcı yalnız simülasyon verisiyle eğitildi. Bu sonuç tezin son aşamasında
  düzeltilmeye çalışılmadı; tezin sınırıdır (bkz. bölüm 6).

## 5. Savunulabilir ve savunulamaz iddialar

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
- "Sistem küçük sensör sapmalarını yakalar." 0,5 °C sapma 0/20 yakalandı (bölüm 3).
- "Fan kaybı yüksek olasılıkla gösterildiyse kesindir." Zor koşulda ve geç başlayan
  arızada fan kaybı çoğunlukla fan uyumsuzluğu sanıldı (bölüm 2).

## 6. Sahaya geçmek için gerekenler

1. Hedef tesisin kendi kanalları: en azından IT yükü, fan komutu ve fan geri bildirimi,
   soğutma gücü ve bağımsız bir referans sıcaklık sensörü.
2. Bakım kayıtlarından etiketlenmiş saha pencereleri ve bunlarla yeniden eğitim. Saha
   test kümesinde hedef tutmayan model kurulmaz ([LEARNING.md](LEARNING.md)).
3. Normal işletimde saatlik yanlış alarm ve başlangıç anı tahmin hatasının sahada
   ölçülmesi.
