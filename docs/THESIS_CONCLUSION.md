# Tez için sonuç

5 Aralık 2026 · Motor 0.9.0 · Sınıflandırıcı `fault-signature-v2`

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
kısa süre değiştirip geri bildirimin izleyip izlemediğine bakmak. Bu kontrol dijital
ikizde ölçüldü (bu bölümün sonunda, "Fan adım testi").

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

**Fan adım testi (dijital ikizde, motor 0.9.0).** Ayırt edici kontrolün işe yarayıp
yaramadığı ikizde ölçüldü. 360 örneklik pencerede, 270. saniyeden (pencerenin %75'i)
başlayarak fan komutu 60 s boyunca 30 puan düşürüldü. Adımdan önceki 10 s ile adımın son
10 s'si karşılaştırıldı. İki okuma kuralı ölçümden önce sabitlendi ve sonuca göre
ayarlanmadı:

- "İzliyor mu": geri bildirimin değişimi komut değişiminin en az beşte biriyse (kazanç
  ≥ 0,2) fan kaybı, değilse fan uyumsuzluğu.
- "Orantılı mı": kazanç, adımdan önceki geri bildirim/komut oranına bölünür. 0,9 ve
  üstü fan kaybıdır (yavaş dönen ama komuta uyan fan), altı fan uyumsuzluğu.

Tohum 0–19, iki koşul (varsayılan ve yukarıdaki zor koşul), iki arıza şiddeti. Her satır
20 fan kaybı ve 20 fan uyumsuzluğu penceresidir:

| Koşul | Şiddet | "İzliyor mu" doğru | "Orantılı mı" doğru |
|---|---|---|---|
| Varsayılan | 1,0 | 40/40 | 40/40 |
| Varsayılan | 0,5 | 20/40 (uyumsuzluk 0/20) | 40/40 |
| Zor | 1,0 | 40/40 | 40/40 |
| Zor | 0,5 | 20/40 (uyumsuzluk 0/20) | 40/40 |

40/40 için %95 Wilson aralığı 0,91–1,00'dır. Yarı şiddette takılı geri bildirim yine
komutun yaklaşık yarısı kadar hareket eder (kazanç 0,48–0,53); "izliyor mu" okuması bunu
fan kaybı sanar. Orantılı kazanç fan uyumsuzluğunda 0,79–0,81, fan kaybında 0,95–1,08
çıktı. Zor koşulda fan kaybının 0,95'i eşiğe (0,9) yakındır; pay dardır.

Sınır: ikizde fan geri bildirimi gürültüsüzdür ve iki arıza ikizde tam olarak geri
bildirimin komuta verdiği yanıtla ayrılır. Ayrım bu yüzden kısmen kurgu gereğidir; saha
sonucu değildir. Gerçek fanda gürültü, sürücü rampası ve bina otomasyonunun örnekleme
aralığı payı daraltır. Panel raporu bu ölçümü ve "orantılı mı" okumasını yazar. Motorun
kayıtlı rapor metni, eski kayıtlar birebir yeniden oynatılsın diye değiştirilmedi.
Ölçüm: `scripts/experiments/fan_step_test.py`.

## 3. Dış incelemenin diğer bulguları (motor 0.7.0 ve 0.8.0)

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
Bölge sıcaklığı hiç değişmiyorsa donmuş sensör ayırt edilemez; gösterdiği değer o zaman
doğrudur.

**Kaba sensör çözünürlüğü (motor 0.8.0).** İkinci dış inceleme, sabit 0,25 °C şartının
kaba sensörlerde yanlış alarm verdiğini bildirdi. Deneme: normal senaryoda giriş ve
referans sıcaklığı yuvarlandı; üç iş yükü × 4,2 ve 7 kW × 20 tohum, 360 örnek (120
pencere, "inceleme ızgarası"). Motor 0.7.0'da 0,5 °C çözünürlükte koşula göre 6/20 ile
20/20 arası, 1 °C'de 0/20 ile 20/20 arası "veri yetersiz" çıktı. İnceleme 0,5 °C için
7–20/20 bildirmişti; burada en düşük değer 6/20 çıktı.

Motor 0.8.0'da diğer sensörden istenen değişim verinin ölçüm adımına bağlıdır. Ölçüm
adımı, penceredeki ardışık iki okuma arasındaki en küçük değişimdir; iki sensörden kaba
olanı sayılır. Şart: diğer sensör en az 0,25 °C **ve** en az 3 ölçüm adımı değişmiş
olmalı. Gerekçe: aynı değeri tekrarlayan sensör bir adıma kadar hareketi gizleyebilir,
diğer sensörün kendi okuması da bir adım gizler; üç adım, tekrarlayan sensörün
göstermediği en az bir tam adımlık gerçek hareket bırakır. Ham sentetik veride ölçüm
adımı sıfıra yakındır, kural motor 0.7.0 ile aynı çalışır.

Yanlış alarm ve gerçek donmayı yakalama (donma: sensör 30. örnekten sonra sabit, aynı
120 pencere; yanlış alarm ayrıca 884 normal pencerede):

| Çözünürlük | Kural | Yanlış alarm (120) | Yanlış alarm (884) | Donma yakalandı: giriş / referans (120) |
|---|---|---|---|---|
| Ham | 0.7.0 ve 0.8.0 | 0 | 0 | 104 / 103 |
| 0,1 °C | 0.7.0 ve 0.8.0 | 0 | 0 | 106 / 106 |
| 0,5 °C | 0.7.0 (sabit 0,25 °C) | 93 | 805 | 100 / 99 |
| 0,5 °C | 2 adım (seçilmedi) | 20 | 267 | 70 / 69 |
| 0,5 °C | **0.8.0 (3 adım)** | **0** | **0** | **54 / 45** |
| 1 °C | 0.7.0 (sabit 0,25 °C) | 80 | 769 | 80 / 80 |
| 1 °C | 2 adım (seçilmedi) | 19 | 119 | 45 / 27 |
| 1 °C | **0.8.0 (3 adım)** | **0** | **0** | **15 / 1** |

İki adım yanlış alarmı bitirmedi; üç adım iki kümede de 0 yanlış alarm verdi ve
seçildi. Bedeli açıktır: kaba sensörde gerçek donma daha az yakalanır. 1 °C
çözünürlükte oda 6 dakikada nadiren 3 °C değişir; donma 120 pencerenin giriş sensöründe
15'inde, referans sensöründe 1'inde yakalandı. İnceleme ızgarası rapor olarak yeniden
çalıştırıldığında motor 0.8.0'da 0,5 ve 1 °C'de hiçbir koşulda "veri yetersiz" çıkmaz.

Bu denemede ayrıca görülen ve bu sürümde değiştirilmeyen bir etki: kaba çözünürlükte
sıcaklık artışı kuralı da yuvarlamadan etkilenir. 7 kW'ta adaysız "inceleme gerekli"
ham veride sabit ve döngüsel yükte 0/20 iken, 0,5 °C'de 7/20 ve 1/20, 1 °C'de 15/20 ve
19/20 çıkar. Toplu iş yükünde ham veride de 19/20'dir; bunu kapasite notu açıklar.

**Karışık çözünürlük ve tesis ayarı (motor 0.9.0).** Motor 0.8.0 ölçüm adımını veriden
çıkarır. İki sensörün çözünürlüğü farklıysa bu tahmin yanılabilir: 1 °C'lik sensör 6
dakikalık pencerede hiç değişmeyebilir, adım o zaman yalnız ince sensörden çıkar ve kural
gereğinden sıkı olur. Deneme: aynı 120 pencere, giriş sıcaklığı 1 °C'ye, referans
sıcaklık 0,1 °C'ye yuvarlandı.

| Ölçüm adımı | Yanlış donma alarmı (120) | Donma yakalandı: giriş / referans (120) |
|---|---|---|
| Veriden (motor 0.8.0 davranışı) | 26 | 47 / 0 |
| Ekipman ayarında bildirilen 1 °C (motor 0.9.0) | 0 | 0 / 0 |

Veriden adımla "yakalanan" 47 pencerenin bir kısmı donma olmadan da alarm veren
pencerelerdir; temiz bir yakalama sayısı değildir. Motor 0.9.0'da ekipman
yapılandırmasına `analysis.temperature_resolution_c` yazılabilir; ölçüm adımı, veriden
çıkan adım ile bildirilen çözünürlüğün büyüğüdür. Bildirilen 1 °C yanlış alarmı bitirdi.
Bedeli: 1 °C çözünürlükte diğer sensörden 3 °C değişim istenir ve bu pencerelerde gerçek
donma hiç yakalanmadı. Ayar verilmezse davranış motor 0.8.0 ile aynıdır. Aynı ayar
bloğu soğutma kapasitesini (varsayılan 10 kW), anma hava debisini ve temel eşikleri
(yüksek giriş sıcaklığı, sıcaklık artışı, sensör uyuşmazlığı, kapasite oranı) tesis
başına okur; verilmeyen her değer motor varsayılanında kalır. Ölçüm:
`scripts/experiments/review_conditions.py mixed`.

**Kapasite sınırında yük.** İncelemenin 8 kW döngüsel yükte 15/20 "inceleme gerekli,
neden yok" sonucu aynen üretildi. Normal senaryoda üç iş yükü × 5–8 kW (yedi düzey) × 20
tohum = 420 pencerede nedensiz "inceleme gerekli" 108 kez çıktı. Hepsinde son üçte
birdeki BT yükü anma soğutma kapasitesinin (10 kW) en az %72'siydi. Motor 0.7.0 eşiği
%70 seçti ve bu 108 raporun hepsine "Soğutma kapasitesi sınırda" gözlemini ve bir kontrol
adımını ekler. Gözlem kendi başına alarm üretmez, yalnız bulunmuş bir anormalliği
açıklar; bu yüzden hiçbir pencerenin durumu değişmedi.

**Değişmeyenler ve eski kayıtlar.** 22 vakalık uçtan uca değerlendirmenin bütün vaka
sonuçları motor 0.6.1, 0.7.0, 0.8.0 ve 0.9.0'da aynıdır; yalnız süreler değişti (0.8.0
ile 0.9.0 arasında 66 yöntem/vaka satırı karşılaştırıldı). Fan, sapma ve kapasite
ölçümleri de 0.9.0'da aynıdır. Eski kayıtlar, sonradan eklenen kurallar kapalı olarak
yeniden oynatılır ve birebir aynı sonucu verir: motor 0.6.1 kayıtları üç kural kapalı,
motor 0.7.0 kayıtları ölçüm adımı kuralı kapalı, motor 0.8.0 kayıtları bildirilen
çözünürlük kapalı (iki gerçek 0.6.1, bir gerçek 0.7.0 ve bir gerçek 0.8.0 kaydıyla test
edildi).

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
  düzeltilmeye çalışılmadı; tezin sınırıdır (bkz. bölüm 6 ve 7).

**Kanal kapsamı (motor 0.9.0).** Kapsam raporu, bir pencerede hangi kanalların
ölçüldüğüne göre teşhis edilebilen ve edilemeyen arıza sınıflarını gerekçesiyle listeler.
Panelde olay raporunda, komut satırında ve LBNL deneyinin `report.json` dosyasında
görünür. Aynı 62 günde yeniden çalıştırıldı; kapsam her dosyada günden güne değişmedi:

| Dosya | Gün | Ölçülen kanal: sıkı / vekil eşleme | Teşhis edilebilen sınıf |
|---|---|---|---|
| SZCAV | 15 | 4/11 / 5/11 | F03, F08 |
| SZVAV | 11 | 4/11 / 5/11 | F03, F08 |
| MZVAV-2-1 | 15 | 4/11 / 5/11 | F03, F08 |
| RTU | 21 | 3/11 / 4/11 | F03, F08 |

Her yerde teşhis edilebilen iki sınıf, eksik sensör verisi (F03) ve haberleşme kaybı
(F08), veri kalitesinden ve zaman damgalarından çıkarılır; belirli bir kanal istemez.
Fiziksel sınıfların çoğunda kuralın okuduğu kanal ölçülmüyor; IT yükü, fan geri
bildirimi ve soğutma gücü hiçbir dosyada yok. Tek istisna kontrol salınımıdır (F09):
santrallerin vekil eşlemesinde kuralın okuduğu giriş sıcaklığı ve fan komutu ölçülür,
ama bu motor sürümü fiziksel teşhis için 11 kanalın hepsini ister. Kapsam raporu böylece
0/44 sonucunu gün gün açıklar. Skorlar değişmedi: 44 arızalı günün 0'ında "inceleme
gerekli", 62 günün hepsinde "veri yetersiz".

## 5. Savunulabilir ve savunulamaz iddialar

Savunulabilir:

- Akış, sentetik ikizde alarmı kaçırmaz. Öğrenilmiş imza, aday sıralamasını kural
  tabanlı yönteme göre belirgin biçimde iyileştirir.
- Her aday ham ölçümden yeniden hesaplanan kanıta bağlıdır. Veri yetersizse sistem
  teşhis uydurmaz, çekimser kalır.

Savunulamaz:

- "Sistem gerçek tesiste %95 doğrulukla arıza bulur." Saha doğruluğu hiç ölçülmedi.
- "Fan kaybı ile fan uyumsuzluğu güvenilir biçimde ayrılır." Pasif ölçümle isabet
  yaklaşık %81'dir. Fan adım testi ikizde 160/160 ayırdı, ama gürültüsüz ikizde ve
  kısmen kurgu gereği; sahada ölçülmedi (bölüm 2).
- "«Yüksek güven» arızanın gerçek olasılığıdır." Model olasılıkları kalibre edilmedi.
  Panel bu yüzden Yüksek / Orta / Düşük güven yazar; sayı yalnız açılır ayrıntıda ve
  "kalibre edilmedi" notuyla durur.
- Komut satırının referans üretecindeki küçük model hatası bir doğrulama değildir. O
  üretici modelle aynı denklemi ve parametreleri kullanır; bu değer yalnızca
  öz-tutarlılıktır. Beş arıza senaryosu ve beş tohumla (25 pencere, 120 örnek)
  ortalama MAE şöyledir: referans üreteç 0,020 °C, `dynamic-1.0` 0,000 °C, modelden
  ayrışan `dynamic-1.1` 0,096 °C (en düşük 0,025, en yüksek 0,213). Ölçüm:
  `scripts/experiments/model_error_by_generator.py`. Hiçbiri saha hatası değildir.
- "Sistem küçük sensör sapmalarını yakalar." 0,5 °C sapma 0/20 yakalandı (bölüm 3).
- "Sistem donmuş sensörü yakalar." Yalnız giriş ve referans sıcaklık sensöründe, yalnız
  bölge sıcaklığı değişirken; 1 °C çözünürlükte 120 donmanın 15'i ve 1'i (bölüm 3).
- "Fan kaybı yüksek olasılıkla gösterildiyse kesindir." Zor koşulda ve geç başlayan
  arızada fan kaybı çoğunlukla fan uyumsuzluğu sanıldı (bölüm 2).

## 6. Modelin ve kapsamın sınırları

Bunlar bu turda düzeltilmeye çalışılmadı; tezde sınır olarak yazılır.

1. **Yalnız simülasyonla eğitildi.** Sınıflandırıcı dijital ikizin ürettiği veriyle
   eğitildi ve test edildi. Halka açık gerçek bina verisinde 44 arızalı günün hiçbirinde
   teşhis üretilmedi (bölüm 4). Gerçek tesisteki doğruluk ölçülmedi.
2. **Fan kaybı ile fan uyumsuzluğu karışabilir.** Sentetik testte iki sınıf yaklaşık
   %81 ayrılır; zor koşulda ve geç başlayan arızada fan kaybı çoğunlukla uyumsuzluk
   sanılır (bölüm 2). Panel ikisinin karışabileceğini ve ayırt edici fan testini yazar.
   Fan adım testi ikizde iki arızayı ayırdı; sahada denenmedi.
3. **0,5 °C sensör sapması yakalanmaz, 1 °C yakalanır.** 0,3 ve 0,5 °C: 0/20; 1 °C:
   20/20 (bölüm 3).
4. **Donma kontrolü yalnız iki sıcaklık sensöründe.** Giriş ve referans sıcaklık
   sensörü birbirine karşı denetlenir. Fan geri bildirimi, hava debisi, soğutma gücü,
   IT yükü, nem, üfleme, dönüş ve ortam sıcaklığı donarsa uyarı verilmez. Kaba
   çözünürlükte iki sıcaklık sensörünün donması da daha az yakalanır (bölüm 3).
5. **Panelden CSV yükleme dar tutuldu.** Panel bir CSV dosyasını `canovatwin-dataset`
   ile aynı doğrulayıcıdan geçirip analiz eder: en fazla 1 MB, dosyanın tamamı denetlenir,
   son 3–600 satır incelenir. Eşlenmeyen kanal "ölçülmüyor" sayılır; 11 kanalın hepsi
   yoksa yalnız veri kalitesi teşhis edilir (bölüm 4). Dosya elle yüklenir; canlı
   bağlantı yoktur.
6. **Olasılıklar kalibre edilmedi.** Panel güven düzeyini Yüksek (≥ 0,80), Orta
   (0,50–0,80) ve Düşük (< 0,50) diye gösterir. Bu bantlar okumayı kolaylaştırır;
   sahadaki gerçek olasılığı göstermez.

## 7. Sahaya geçmek ve gelecek çalışma

1. Hedef tesisin kendi kanalları: en azından IT yükü, fan komutu ve fan geri bildirimi,
   soğutma gücü ve bağımsız bir referans sıcaklık sensörü.
2. Bakım kayıtlarından etiketlenmiş saha pencereleri ve bunlarla yeniden eğitim. Saha
   test kümesinde hedef tutmayan model kurulmaz ([LEARNING.md](LEARNING.md)).
3. Normal işletimde saatlik yanlış alarm ve başlangıç anı tahmin hatasının sahada
   ölçülmesi.
4. Donma kontrolünün diğer kanallara genişletilmesi ve fan adım testinin gerçek bir
   fanda denenmesi.
5. Fiziksel teşhisin 11 kanalın hepsi yerine yalnız kuralın okuduğu kanallarla
   çalışması. Kapsam raporu her sınıfın hangi kanala bağlı olduğunu zaten listeler;
   eksik kanalla teşhisin doğruluğu ayrıca ölçülmelidir.

## 8. Ürünleşme için gerekenler

Bunlar bir alıcının satın alma kararı için istediği, bu tezde yapılmayan işlerdir.
Sistemin korunacak ilkeleri değişmez: salt okunur, bulutsuz, emin değilse çekimser,
izlenebilir sayılar ve açık yazılmış sınırlar.

1. **Canlı BMS bağlantısı.** Bugün veri dijital ikizden ya da elle yüklenen CSV'den
   gelir. Bina otomasyon sisteminden (BMS) salt okunur, tek yönlü bir okuyucu gerekir
   (ör. BACnet veya BMS'in dışa aktarım arayüzü). Sistem cihaza komut yazmaz; bağlantı
   kesintisi veri kalitesi olayı olarak görünür.
2. **Kurumsal giriş ve roller.** Bugün iki paylaşılan erişim anahtarı (okuyucu ve
   yazar) var. Kurumsal kimlik doğrulama (ör. OIDC veya SAML ile tek oturum), kişi
   başına hesap, en az okuyucu, teknisyen ve yönetici rolü ve denetim izinde gerçek kişi
   adı gerekir.
3. **Bildirim.** Bugün olay yalnız panelde görünür. E-posta veya kurumun mesajlaşma
   aracına bildirim, nöbet saatleri ve aynı olay için tekrar bildirimin bastırılması
   gerekir.
4. **Çoklu ünite ve veritabanı.** Bugün tek dosyalı SQLite ve tek süreçli sunucu var.
   Çok sayıda ünite ve eşzamanlı yazma için sunucu veritabanı (ör. PostgreSQL), tesis ve
   ünite hiyerarşisi, yedekleme ve kayıt saklama süresi gerekir.
5. **Kalibrasyon.** Model olasılıkları kalibre edilmedi. Sahadan etiketli pencerelerle
   kalibrasyon ve güvenilirlik eğrisi gerekir; o zamana kadar panel yalnız Yüksek / Orta
   / Düşük güven gösterir.
6. **Saha verisi ve yeniden eğitim.** Bölüm 7'deki kanallar ve etiketli saha pencereleri.
   Teknisyen geri bildirimi (doğru teşhis, yanlış alarm, başka neden, bilinmiyor) etiket
   kaynağı olabilir; bugün denetim izine yazılır, analiz sonucunu değiştirmez.
7. **Pilot kabul ölçütleri.** Alıcı şu hedefleri önerdi; hiçbiri ölçülmedi ve pilot
   başlamadan yazılı olarak kabul edilmelidir:
   - soğutma arızalarının en az %60'ı teknisyenden önce işaretlenir;
   - ünite başına haftada en fazla 1 yanlış alarm;
   - teknisyenlerin en az %70'i uyarıyı "faydalıydı" diye değerlendirir;
   - 3 ay boyunca veri kesintileri yakalanır.

   Bugünkü dört geri bildirim seçeneği "faydalıydı" sorusunu doğrudan sormaz; bu ölçütün
   nasıl sayılacağı, pilotun süresi ve ünite sayısı önceden tanımlanmalıdır.
8. **Kurulum ve işletim.** Yerinde kurulum paketi, sürüm yükseltme yolu (veritabanı
   şeması bugün yerinde yükseltilir), yedekten geri dönme denemesi ve bağımsız bir
   güvenlik incelemesi.
